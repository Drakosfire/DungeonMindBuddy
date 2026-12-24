"""Verify the serving candidate's original Jev prefix without changing old captures."""
from hashlib import sha256
import json
from uuid import UUID

SCHEDULER = "4a708aec5a4ca243aa236261f52d50c0e83cc9f8ed2de688fd8993a932d69714"


def require(ok):
    if not ok:
        raise ValueError("Unbound Jev Domain and Action")


def check_prefix(directory, record, prompts, observations, identity):
    # Runtime imports are intentionally local. The control predates this contract.
    from application_state.agent_conversation.domain_link import DomainLinkV1, verify_action_v1
    from application_state.agent_conversation.jev_retrieval_contract import NativeRetrievalDecisionInputV2

    (domain,) = record["domains"]
    (action,) = record["openings"]
    require(domain["provider"] != action["provider"] and len(prompts) >= 2)
    wires = []
    for witness, prompt in zip((domain, action), prompts[:2], strict=True):
        require(all(witness[k] == v for k, v in identity.items()))
        require(prompt["api_mode"] == "decision"
                and prompt["provider_attempt_id"] == witness["provider"]
                and prompt["payload_sha256"] == witness["digest"])
        path = directory.parent / "artifacts/out/agent_request_evidence" / (str(UUID(prompt["evidence_id"])) + ".json")
        wire = path.read_bytes()
        require(sha256(wire).hexdigest() == witness["digest"])
        wires.append(wire)
    (response,) = [
        material["text"]
        for event in observations if event["kind"] == "context_snapshot"
        and event.get("stage") == "after" and prompts[0]["sequence"] < event["sequence"] < prompts[1]["sequence"]
        for material in event["materials"]
        if material["item_id"] == "unvalidated-native-retrieval-result:" + domain["provider"]
    ]
    parent = NativeRetrievalDecisionInputV2.model_validate_json(action["parent"])
    link = DomainLinkV1.model_validate_json(action["link"])
    require(str(parent.parent_attempt_id) == action["provider"]
            and str(link.provider_attempt_id) == domain["provider"])
    verify_action_v1(parent, link, domain_request=wires[0], domain_response=response, action_request=wires[1])
    require(record["events"][1]["result"] == link.pi_vote())
    return dict(action_parent=parent.digest, action_envelope=action["digest"],
                action_request_id=str(parent.request_id), domain_link=link.model_dump(mode="json"),
                domain_provider_attempt_id=domain["provider"], domain=link.selected,
                domain_probabilities=json.loads(response)["answers"]["domain"]["probabilities"])


def check_ledger(summary, events):
    """Compare both authorizations read from SQL with the verified request sequence."""
    if summary.get("scheduler") != SCHEDULER:
        return
    first, second = [e for e in events if e.get("domain_step") is not None]
    link = summary["domain_link"]
    require(first["kind"] == second["kind"] == "native_retrieval_authorized_v1"
            and first["domain_step"] == "domain_v1" and second["domain_step"] == link
            and first["sequence"] < second["sequence"]
            and first["provider_attempt_id"] == link["provider_attempt_id"]
            and first["decision_request_id"] == link["decision_request_id"]
            and first["parent_request_sha256"] == link["parent_sha256"]
            and first["envelope_sha256"] == link["envelope_sha256"]
            and second["provider_attempt_id"] == summary["opening_provider_attempt_id"]
            and second["decision_request_id"] == summary["action_request_id"]
            and second["parent_request_sha256"] == summary["action_parent"]
            and second["envelope_sha256"] == summary["action_envelope"])
