"""Partition already authorized sources. This never grants access to new pages."""

from dataclasses import replace

from ..integrations.worldkeeper.corpus_topology import (
    PublicationHold,
    publication_batches,
)


def scoped_batches(result, owners, limit, *, legacy=False):
    active = result.active
    scopes = {}
    findings = result.admission.findings
    for f in findings:
        if f.local_id in scopes:
            raise ValueError("Duplicate local claim ID")
        campaigns = set()
        for alias in (*f.current, *f.earlier):
            s = result.passages[alias].source
            if (
                s.world != active.world
                or s.recap != active.recap
                or (alias in f.current) != (s == active)
            ):
                raise ValueError("Inconsistent source")
            if s.recap and s.campaign != active.campaign:
                raise ValueError("Foreign recap")
            owner = owners[s.document]
            if s.campaign not in (None, active.campaign, owner):
                raise ValueError("Campaign has no source authority")
            if owner not in (None, active.world):
                campaigns.add(owner)
            if s.campaign:
                campaigns.add(s.campaign)
        if len(campaigns) > 1:
            raise ValueError("Incompatible campaign support")
        scopes[f.local_id] = next(iter(campaigns), None)
    groups = {}
    holds = []
    for f in findings:
        scope = scopes[f.local_id]
        foreign = {t for t in f.related if t in scopes and scopes[t] != scope}
        for i, t in enumerate(f.record.get("links", ())):
            if t in foreign:
                holds.append(PublicationHold(f.local_id, "different_scope", t, i))
        groups.setdefault(scope, []).append(
            replace(f, related=tuple(t for t in f.related if t not in foreign))
        )
    jobs = []
    for scope, group in sorted(groups.items(), key=lambda item: item[0] or ""):
        batches, held = publication_batches(tuple(group), limit, legacy=legacy)
        holds.extend(held)
        for batch in batches:
            scoped = result
            if scope != active.campaign or any(
                result.passages[a].source.campaign != scope for a in batch.aliases
            ):
                if active.recap or not scope:
                    raise ValueError("Invalid scope change")
                passages = {}
                for a in batch.aliases:
                    p = result.passages[a]
                    passages[a] = replace(p, source=replace(p.source, campaign=scope))
                scoped = replace(
                    result, active=replace(active, campaign=scope), passages=passages
                )
            jobs.append((batch, scoped))
    return jobs, holds
