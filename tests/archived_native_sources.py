"""Reconstruct historical whole-body test records outside fresh conversation retrieval."""
from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
from application_state.agent_conversation.native_corpus import NativeCorpusCapture


def archived_sources(prepared):
    access = prepared.access
    sources = sorted((item.source_artifact.source_artifact_id, item.source_revision.source_revision_id,
                      sorted(item.evidence_ref_ids)) for item in prepared.admitted_source_metadata
                     if item.evidence_ref_ids)
    if not sources:
        return NativeCorpusCapture(prepared.authority, (), {}, 0)
    opened = owner.open_admitted_native_text_batch(access, [refs[0] for _, _, refs in sources])
    snapshot = access.source_view.get_provenance_snapshot(
        artifact_ids=[a for a, _, _ in sources], revision_ids=sorted(r for _, r, _ in sources))
    members, bodies = [], {}
    for (artifact, revision, refs), result in zip(sources, opened, strict=True):
        ref = refs[0]
        if result.status != 'available':
            for ref in refs[1:]:
                result = owner.open_admitted_native_text(access, ref)
                if result.status == 'available':
                    break
        if result.status != 'available':
            continue
        member, text = owner._build_native_corpus_member(prepared, access.parsed.get_evidence(ref), result, snapshot)
        members.append(member)
        bodies[artifact, revision] = text
    return NativeCorpusCapture(prepared.authority, tuple(members), bodies, len(sources) - len(members))
