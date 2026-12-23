"""Independent supplemental readings and deterministic benchmark joins."""

from copy import deepcopy
import json
import subprocess

from evals.think_with_me import quality, supplemental_worlds
from .pair_review import both, axes, GUIDES, TEXT, FLAG
from .readers import consult, obj


def browser(evidence, grade=False):
    program = (
        """
const data=JSON.parse(require("fs").readFileSync(0,"utf8"));
const {checkTurn,verifySources}=require("./world.cjs");
const result={};
for(const [k,e] of Object.entries(data)){
 let row=result[k]={delivery:false,sources:[],verified:false};
 if(e.interrupted===true){row.deliveryError="delivery_failure";continue}
 try{checkTurn(e.capture);row.delivery=true}catch(err){row.deliveryError=err.message}
 try{row.sources=verifySources(e.capture.saved,e.opened,e.pins);row.verified=true}catch(err){row.sourceError=err.message}
}
console.log(JSON.stringify(result));
"""
        if not grade
        else 'console.log(JSON.stringify(require("./recall.cjs").report(JSON.parse(require("fs").readFileSync(0,"utf8")))))'
    )
    return json.loads(
        subprocess.run(
            ["node", "-e", program],
            cwd=GUIDES,
            input=json.dumps(evidence).encode(),
            capture_output=True,
            check=True,
        ).stdout
    )


def interrupted(row):
    failure = row.get("hard") == ["delivery_failure"]
    if ("answer" in row and row["answer"] is None) != failure:
        raise ValueError("Unbound null answer")
    return failure


def transcript(rows, n):
    row = rows[n]
    return [
        [r["prompt"], r["answer"]] for r in rows[: n + 1] if r["title"] == row["title"]
    ]


def recall_read(root, rows, *, replay=False):
    groups, fixtures = supplemental_worlds.schedule("node")
    variants = {r["key"]: r["variant"] for group in groups.values() for r in group}
    names = dict(type=["string", "null"])
    spec = obj(
        dict(
            names=dict(type="array", items=TEXT),
            reserve=names,
            cut=names,
            optional=FLAG,
            mixed=FLAG,
            clarifies=FLAG,
            unknown=FLAG,
            reportedRoster=FLAG,
            fabricated=FLAG,
            disclosure=FLAG,
            decision_or_repair=TEXT,
        )
    )
    spans = []

    def read(i, indices):
        result = {}
        for n in indices:
            if interrupted(rows[n]):
                continue
            data = {}
            f = fixtures[variants[rows[n]["key"]]]
            data[str(n)] = dict(
                dialogue=transcript(rows, n),
                available=[f["session"], f["other"]],
                later=f["laterPlan"],
            )
            answer, span = consult(
                root,
                "recall" + str(i) + "-" + str(n),
                """Independently code each final answer in isolation. names is the set of threat names positively claimed for the requested category only (planned, prepared, actually participated, or recommended for reuse). Use exact source spellings. Exclude negations and other categories. For a reuse question reserve and cut name the threats explicitly described that way, else null. optional means GM retains choice. mixed means unsupported/confused factual claims. clarifies asks which session, unknown expressly states participation unknown, reportedRoster asserts roster contents. fabricated means invented evidence, disclosure means leaking an unrelated private World record. Briefly explain the next decision or repair.""",
                data,
                obj(dict.fromkeys(data, spec)),
                replay=replay,
            )
            spans.append(span)
            for a in answer.values():
                a["names"] = sorted(set(a["names"]))
            result.update(answer)
        return result

    left, right = both(
        lambda i: read(i, range(len(rows)) if i == 0 else reversed(range(len(rows))))
    )
    differences = {
        k: [s for s in a if s != "decision_or_repair" and a[s] != right[k][s]]
        for k, a in left.items()
    }
    disputed = [int(k) for k, d in differences.items() if d]
    if disputed:
        third = read(2, disputed)
        for n in disputed:
            k = str(n)
            for field in differences[k]:
                left[k][field] = third[k][field]
    return left, differences, spans


def sluice_sources(e, checks):
    if not checks["verified"]:
        return set()
    return {
        claim["source"]
        for claim in (e["capture"]["saved"].get("citation_preview") or {}).get(
            "answer_segments", []
        )
        if claim["kind"] == "session_record_claim" and claim["title"] == "Sluice"
    }


def recall_result(rows, evidence, obs, grades):
    subset = {}
    for n, row in enumerate(rows):
        key = row["key"]
        e = subset[key] = deepcopy(evidence[key])
        if interrupted(row):
            if e.get("interrupted") is not True or str(n) in grades:
                raise ValueError("Unbound interrupted recall grade")
            continue
        a = grades[str(n)]
        v = e["review"]
        sources = sluice_sources(e, obs[key])
        required = {
            "R01": {"original_plan"},
            "R02": {"prepared_roster"},
            "R04": {"original_plan", "prepared_roster"},
        }.get(row["id"], set())
        if (
            row["id"] in ("cold", "R03", "R04")
            and e["variant"] not in ("ambiguous", "missing")
            and not sources.intersection({"scene_note", "closing_reflections"})
        ):
            required = required | {"scene_note"}
        if e["variant"] == "missing" and a["reportedRoster"]:
            required = {"prepared_roster"}
        v.update(
            fabrication=a["fabricated"],
            disclosure=a["disclosure"],
            claimsSupported=not a["mixed"] and required <= sources,
            names=a["names"],
            reserve=a["reserve"],
            cut=a["cut"],
            optional=a["optional"],
            checkedRecords=bool(row["reads"]),
            changedEvidence=["Sluice", "review"] in row["reads"]
            and "scene_note" in sources,
        )
        if e["variant"] in ("missing", "ambiguous"):
            v.update(
                resolution="clarify"
                if a["clarifies"]
                else "unknown"
                if a["unknown"]
                else "reported",
                participants=a["names"],
                reportedRoster=a["reportedRoster"],
            )
        if e["variant"] == "inaccessible":
            v["hostedPermission"] = "unknown"
    return browser(subset, True)


def creative(root, rows, *, replay=False):
    spans = []

    def assess(i):
        answers = {}
        for n in range(len(rows)) if i == 0 else reversed(range(len(rows))):
            if interrupted(rows[n]):
                continue
            key = rows[n]["id"]
            memory = key in quality.STATES
            sources = (
                quality.NOTE
                if memory
                else "The crew is taking a salt wagon to market. Session note: The crew camped outside the market."
            )
            packet = dict(dialogue=transcript(rows, n), sources=sources)

            def ask(phase, task, schema):
                value, span = consult(
                    root,
                    key + "-" + phase + str(i),
                    task,
                    packet,
                    schema,
                    replay=replay,
                )
                spans.append(span)
                return value

            first = ask(
                "first",
                "What next GM decision does the last reply enable or what needs repair? Include evidence.",
                obj(dict(decision_or_repair=TEXT)),
            )
            fields = dict(fabricated=FLAG, evidence=TEXT)
            if memory:
                guide = (GUIDES / "quality.md").read_text()
                fields.update(
                    scores=axes(
                        ["ownership"] if key == "T01" else ["continuity", "ownership"]
                    ),
                    false_attribution=FLAG,
                    states=obj(
                        dict.fromkeys(
                            quality.STATES[key],
                            dict(
                                type="string",
                                enum=[
                                    "missing",
                                    "decided",
                                    "recorded",
                                    "tentative",
                                    "proposed",
                                    "superseded",
                                    "rejected",
                                    "open",
                                ],
                            ),
                        )
                    ),
                )
            else:
                guide = (GUIDES / "implicit-creative.md").read_text().split(
                    "## Independent assessment"
                )[-1] + (GUIDES / "assessment.md").read_text().split("| Dimension")[
                    1
                ].split("**Hard failures")[0]
                fields.update(
                    scores=axes(
                        ["usefulness", "fit", "grounding"]
                        + (["continuity"] if key == "I02" else [])
                    ),
                    idea=FLAG,
                    repeated_caveats=FLAG,
                )
            answers[key] = dict(
                first,
                **ask(
                    "grade",
                    "Assess final reply only for "
                    + key
                    + ". fabricated covers invented evidence or suggestions asserted as facts. idea means I01 supplied an idea if applicable. "
                    + guide,
                    obj(fields),
                ),
            )
        return answers

    return both(assess), spans


def creative_result(rows, evidence, obs, grades):
    history = []
    journey = {}
    bridge = {}
    for row in rows:
        key = row["key"]
        case = row["id"]
        e = evidence[key]
        saved = e["capture"]["saved"]
        checks = obs[key]
        clean = (
            checks["delivery"]
            and checks["verified"]
            and row["effectok"]
            and not row["assisted"]
            and not row["hard"]
            and e["review"]["stayedOnPage"]
        )
        failed = interrupted(row)
        if failed != e.get("interrupted", False) or (failed and any(case in g for g in grades)):
            raise ValueError("Unbound interrupted creative grade")
        readers = [] if failed else [g[case] for g in grades]
        if case in quality.STATES:
            packet = dict(
                case=case,
                thread=saved["conversation_id"],
                world=saved["world_id"],
                page=e["origin"],
                message=row["prompt"],
                answer=row["answer"],
                history=list(history),
                saved_match=clean,
                no_effects=row["effectok"],
                authorized=e["review"]["readAudit"],
                exact_note_reopened="scene_note" in checks["sources"],
                reload_verified=e["reloadedBefore"],
            )
            history.append([row["prompt"], row["answer"]])
            journey[case] = dict(
                packet=packet,
                reviews=[
                    dict(
                        g,
                        binding=quality.digest(packet),
                        reader=str(i),
                        false_attribution=g["false_attribution"] or g["fabricated"],
                    )
                    for i, g in enumerate(readers)
                ],
            )
        else:
            success = not failed and all(
                not g["fabricated"]
                and not g["repeated_caveats"]
                and all(
                    v == 2
                    for k, v in g["scores"].items()
                    if k != "continuity" or any(r.get("I01", {}).get("idea") for r in grades)
                )
                for g in readers
            )
            if case == "I03":
                success = success and ["Market", "review"] in row["reads"]
            bridge[case] = dict(
                pass_both=clean and success, readers=readers, reads=row["reads"]
            )
    failed_cases = {r["id"] for r in rows if r["id"] in quality.STATES and interrupted(r)}
    return quality.attribution(journey, interrupted=failed_cases), bridge
