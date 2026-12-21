# B02 · Mireward development pages

Use only the seven Markdown documents in the original campaign memory development manifest. Validate the unchanged identity and temporal contracts locally. Save one reviewed internal lore page per document in a fresh loopback App clone. Derive the title from the parent directory and file stem because both characters use the same filename. The titles expose source names, including the canonical spelling, so recognition alone cannot establish cross-source identity.

Before the first Send and after the last reload, call `campaign_pages.verify(world, pins)` in the same disposable lab. Check the full page inventory, World, revision identifiers, metadata, title, raw body and digest. On this release the first commit also creates an identical working copy at revision one. Reject drift and any working copy selected instead of the committed body.

Run `python -m pytest tests/test_benchmark_families.py -k campaign` under the managed test runner. The integration test needs B02_TEST_TEMPLATES (App/Core clone identities as JSON), B02_TEST_OWNER, B02_TEST_READER and B02_TEST_BUNDLE from the isolated [local Home lab](../creative_partner/home.md). It starts Home without a Send, checks a wrong revision and a second import are rejected, and verifies saved pages again after browser startup.

This checks the saved-page route only. These pages are neither ingested entities nor ended play sessions. No held-out data, answers, model requests, access to another benchmark's World or product score.
