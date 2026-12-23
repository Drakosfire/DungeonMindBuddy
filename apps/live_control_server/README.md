# Buddy API contributor guide

Use the [startup guide](../../README.md#start-here) to select a local environment.
The [disposable fixture website](../../Docs/Runbooks/RUNBOOK-local-play-dogfood.md#disposable-fixture-website)
provides the real API and UI with an owned synthetic database.

## Find the owner of a request

1. Start at [main.py](main.py) for FastAPI assembly and hosted request handling.
   Find the endpoint in [routes](routes/) and its request and response types in
   the route, [models](models/) or the product [schemas](../../schemas/live/).
   The frontend transport and clients live in the [UI API package](../live-control-ui/src/api/).
2. Follow the route's imports to its orchestration in [services](services/).
   Use the [capability routes](../../Docs/Guides/GUIDE-surface-contributor-map.md#capability-routes)
   to find the owning service and focused checks. Use the
   [World ownership and action grants contract](../../Docs/Design/DESIGN-world-ownership-and-action-grants-core.md)
   for access and mutation semantics.
3. For Buddy-owned writes, continue to the [application-state guide](../../src/application_state/README.md).
   For World knowledge and publication, follow the
   [source-ingestion contributor map](../../Docs/Guides/GUIDE-source-ingestion-and-evidence.md)
   to the external authority.

## Focused checks

| Boundary | Example selector |
| --- | --- |
| Route registration in OpenAPI | [Live Control API tests](../../tests/test_live_control_server.py), `test_openapi_contains_required_live_paths` |
| Hosted World scope and request validation | [Hosted access tests](../../tests/test_hosted_native_graph_access.py), `test_query_selector_cannot_override_typed_body_scope` |
| Public guest read and release pin | [Guest route tests](../../tests/test_guest_release_public_routes.py), `test_hosted_guest_read_boundary_and_pointer_pinning` |

These three selectors are Python-only. Run the case that exercises your
change from the repository root. For example:

```sh
uv run --locked pytest -q tests/test_live_control_server.py::test_openapi_contains_required_live_paths
```

For tests that request an App-state database, use the
[focused PostgreSQL commands](../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks).
