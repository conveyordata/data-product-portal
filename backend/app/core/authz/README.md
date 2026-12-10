# Authorization checks

Routes check access with `Authorization.enforce(action, resolver)`; services with `Authorization(db).has_access(...)`. How Casbin decides is described in `app/authorization/casbin/README.md`.
A route declares one check: `Authorization.enforce(action, resolver, object_id=...)`, or a combination of checks with `Authorization.all_of(...)` or `Authorization.any_of(...)`, which take checks or other combinations, need at least two, and run in order. Each check resolves its own object. `tests/app/shared/test_router.py` fails for a route with more than one.

## Resolving the object

`Authorization.enforce` checks the object named by its `object_id` parameter (`id` by default).
The resolver reads that value only from where the endpoint declares it, so a value of the same name elsewhere in the request is ignored.
The key must be a path param, an unaliased single-value query param, or an unaliased field of a single JSON body model, and its value must be a string; anything else falls back to `*`.
`tests/app/shared/test_router.py` fails for any enforced route that breaks this rule.
