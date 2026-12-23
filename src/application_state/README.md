# Buddy application-state contributor guide

The [application-state architecture](../../Docs/Design/ARCHITECTURE-application-state-layer.md)
owns durable Buddy state, transaction boundaries and migration rules. Buddy
state uses a logical PostgreSQL database separate from DungeonMind's World
authority. See the [workspace document identity contract](../../Docs/Design/CONTRACT-workspace-document-identity-v1.md)
for saved document identity and revision pins.

## Follow a write

Start from the [API route](../../apps/live_control_server/README.md#find-the-owner-of-a-request)
and follow it to the domain service, such as [Content](content/service.py).
The domain owns its invariants and SQL. The [unit of work](unit_of_work.py)
owns the transaction, and [config.py](config.py) resolves the App-state DSN.
The [layering contract](../../Docs/Design/ARCHITECTURE-application-state-layer.md#6-domain-service--repository--transaction-layering)
defines the responsibility of each layer.

[Migration ownership](../../Docs/Design/ARCHITECTURE-application-state-layer.md#5-migration-and-schema-ownership)
covers the [Alembic configuration](alembic.ini) and [revisions](migrations/versions/).
Serving checks the schema head. Upgrades are explicit. Use the
[disposable App database](../../Docs/Runbooks/RUNBOOK-local-play-dogfood.md#disposable-app-database-for-development)
for local work and the [authority recovery runbook](../../Docs/Runbooks/RUNBOOK-application-state-authority-recovery.md)
for recovery or replacement.

## Focused checks

| Boundary | Prerequisite | Example selector |
| --- | --- | --- |
| Test database assignment | Python-only | [Fixture tests](../../tests/test_application_state_database_fixture.py), `test_local_ci_never_allocates_or_falls_back_without_owner` |
| App-state isolation from World authority | Owned PostgreSQL fixture | [Authority tests](../../tests/application_state/test_application_state_authority.py), `test_isolation_rejects_world_authority_dsn` |
| Stale writes and transaction rollback | Owned PostgreSQL fixture | [Content PostgreSQL tests](../../tests/application_state/test_plan_work_object_postgres.py), `test_working_copy_cas_rejects_stale_autosave` and `test_transaction_failure_before_commit_leaves_no_partial_revision` |
| Schema-head checks | Owned PostgreSQL fixture | [Content PostgreSQL tests](../../tests/application_state/test_plan_work_object_postgres.py), `test_behind_head_fails_closed_without_mutating_schema` |

Run the Python-only check from the checkout root.

```sh
uv run --locked pytest -q tests/test_application_state_database_fixture.py::test_local_ci_never_allocates_or_falls_back_without_owner
```

For the PostgreSQL selectors, use the [focused PostgreSQL commands](../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks).
The shared fixture requests an owned database for tests under
`tests/application_state/`, including the DSN guard case.
