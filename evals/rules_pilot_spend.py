"""Host-side dollar reservations shared by all workers of one rules pilot run."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3

DEEPSEEK_FLASH = "deepseek/deepseek-v4.1-flash-1017"
GLM_FLASH = "z-ai/glm-5.3-flash"


@dataclass(frozen=True)
class PilotRoute:
    endpoint: str
    reasoning: str
    context_tokens: int

    def identity(self, model: str) -> dict:
        return {"model": model, "endpoint": self.endpoint, "reasoning": self.reasoning}


PILOT_ROUTES = {
    DEEPSEEK_FLASH: PilotRoute("deepinfra/fp8", "none", 1_048_576),
    GLM_FLASH: PilotRoute("relace/fp4", "low", 1_048_576),
}


def route_identity(model: str) -> dict:
    return PILOT_ROUTES[model].identity(model)


class SpendLimitExceeded(RuntimeError):
    """A paid request cannot fit within the run's remaining budget."""


@dataclass(frozen=True)
class PilotTariff:
    """Conservative upper bounds, with prices in nanodollars per token."""

    model: str
    input_tokens_ceiling: int
    input_rate: int
    output_rate: int

    def __post_init__(self):
        if self.model not in PILOT_ROUTES:
            raise ValueError("an explicit rules pilot route is required")
        for value in (self.input_tokens_ceiling, self.input_rate, self.output_rate):
            if type(value) is not int or value <= 0:
                raise ValueError("finite positive token ceilings and prices are required")


class PilotSpend:
    """Reserve before dispatch. Preserve the full reservation for unknown bills."""

    def __init__(self, path: Path, *, cap: int | None, tariff: PilotTariff):
        if cap is not None and (type(cap) is not int or cap <= 0):
            raise ValueError("a positive cumulative cap in nanodollars is required")
        self.path = path
        self.cap = cap
        self.tariff = tariff
        configuration = (cap, tariff.model, tariff.input_tokens_ceiling,
                         tariff.input_rate, tariff.output_rate)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS budget (
                cap INTEGER, model TEXT, input_ceiling INTEGER,
                input_rate INTEGER, output_rate INTEGER)""")
            db.execute("""CREATE TABLE IF NOT EXISTS dispatch (
                id INTEGER PRIMARY KEY, arm TEXT NOT NULL, stage TEXT NOT NULL,
                reserved INTEGER NOT NULL, billed INTEGER)""")
            previous = db.execute("SELECT * FROM budget").fetchone()
            if previous is None:
                db.execute("INSERT INTO budget VALUES (?, ?, ?, ?, ?)", configuration)
            elif previous != configuration:
                raise ValueError("workers must share the same cap and tariff")

    def reserve(self, *, arm: str, stage: str) -> int:
        if not arm or not stage:
            raise ValueError("arm and stage are required")
        # Reserve independently for the full provider window in each
        # billing category. This is accounting only and is never sent.
        amount = self.tariff.input_tokens_ceiling * (self.tariff.input_rate + self.tariff.output_rate)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            used, overrun = db.execute(
                """SELECT COALESCE(SUM(COALESCE(billed, reserved)), 0),
                          MAX(billed > reserved) FROM dispatch"""
            ).fetchone()
            if overrun:
                raise SpendLimitExceeded("a provider charge exceeded its reservation")
            if self.cap is not None and amount > self.cap - used:
                raise SpendLimitExceeded("provider request exceeds the remaining run cap")
            cursor = db.execute(
                "INSERT INTO dispatch (arm, stage, reserved) VALUES (?, ?, ?)",
                (arm, stage, amount),
            )
            return cursor.lastrowid

    def settle(self, reservation: int, *, actual_bill: int) -> None:
        """Release unused funds only for an authoritative, final provider charge."""
        if type(actual_bill) is not int or actual_bill < 0:
            raise ValueError("a final nonnegative bill in nanodollars is required")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT reserved FROM dispatch WHERE id = ? AND billed IS NULL",
                (reservation,),
            ).fetchone()
            if row is None:
                raise ValueError("unknown or settled provider charge")
            db.execute("UPDATE dispatch SET billed = ? WHERE id = ?", (actual_bill, reservation))
        # Commit the actual charge and block future dispatch before alerting the caller.
        if actual_bill > row[0]:
            raise SpendLimitExceeded("a provider charge exceeded its reservation")
