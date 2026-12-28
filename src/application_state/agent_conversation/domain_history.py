"""Constrain Domain to the first provider slot and bind the only permitted successor."""
from . import types as t
from .domain_link import DomainLinkV1, verify_action_v1


def check_domain_history(events, surface):
    """Check persisted prefixes too. A received Domain response grants no work."""
    from .native_retrieval import NativeRetrievalAuthorizedV1

    previous = None
    pending = None
    outcomes = []
    for event in events:
        step = getattr(event, "domain_step", None)
        if pending is not None:
            if type(event) is t.ProviderOutcomeEventV1:
                if event.provider_attempt_id != pending.provider_attempt_id:
                    raise ValueError("Domain outcome belongs to another call")
                outcomes.append(event)
                continue
            if not isinstance(step, DomainLinkV1):
                raise ValueError("Only the linked Action may follow Domain")
        if step is not None:
            if (type(event) is not NativeRetrievalAuthorizedV1 or surface not in ("world", "play")
                    or bool(event.play_intent_opening) != (surface == "play") or event.build_context is not None):
                raise ValueError("Invalid Domain surface")
            if step == "domain_v1":
                if previous is not None:
                    raise ValueError("Domain must be the first provider")
                pending = event
            elif (pending is None or not isinstance(step, DomainLinkV1)
                  or [o.outcome for o in outcomes] != ["sdk_entered", "response_received"]
                  or outcomes[-1].response_sha256 not in (None, step.response_sha256)
                  or step.provider_attempt_id != pending.provider_attempt_id
                  or step.decision_request_id != pending.decision_request_id
                  or step.parent_sha256 != pending.parent_request_sha256
                  or step.envelope_sha256 != pending.envelope_sha256
                  or event.provider_attempt_id == pending.provider_attempt_id
                  or event.decision_request_id == pending.decision_request_id):
                raise ValueError("Action lacks the original acknowledged Domain attempt")
            else:
                pending = None
        if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
            previous = event


def verify_domain_capture(turn, trace, parent, link, proof, *, flash=False):
    from .native_retrieval import verify_response_capture

    raw = proof["domain_response_json"]
    verify_response_capture(turn, trace, f"unvalidated-native-retrieval-result:{link.provider_attempt_id}", raw)
    verify_action_v1(parent, link, domain_request=proof["domain_request_json"].encode(),
                     domain_response=raw, flash=flash, action_request=proof["request_json"].encode())
