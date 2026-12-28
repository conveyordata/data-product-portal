# Authorization checks

Routes check access with `Authorization.enforce(action, resolver)`; services with `Authorization(db).has_access(...)`. How Casbin decides is described in `app/authorization/casbin/README.md`.
A route declares one check: `Authorization.enforce(action, resolver, object_id=...)`, or a combination of checks with `Authorization.all_of(...)` or `Authorization.any_of(...)`, which take checks or other combinations, need at least two, and run in order. Each check resolves its own object. `tests/app/shared/test_router.py` fails for a route with more than one.

## Resolving the object

`Authorization.enforce` checks the object named by its `object_id` parameter (`id` by default).
The resolver reads that value only from where the endpoint declares it, so a value of the same name elsewhere in the request is ignored.
The key must be a path param, an unaliased single-value query param, or an unaliased field of a single JSON body model; declared any other way, it is not found and the check runs on `*`.
`tests/app/shared/test_router.py` fails for any enforced route that breaks this rule.
When the request has no value for the key, or the JSON body gives it as `null`, the check runs on `*`.
A value that is not a UUID string, such as `not-a-uuid`, `*` or a JSON number, is rejected with the 422 FastAPI gives for an invalid UUID, before the check runs, so it never reaches a lookup.
`DataProductNameResolver` is the exception: its key is a Data Product namespace, and an unknown namespace means `*`.

## Checking access without a request

The check-access endpoint (`GET /api/v2/authz/access/{action}`) picks the resolver with `resolver_for(action)` and looks up the object's parent and Domain with that resolver's `context`, the same lookup an enforced route uses.
A route must therefore use a resolver for the kind of resource its action targets (a subclass of `resolver_for(action)`), or the endpoint and the route can disagree. `tests/app/shared/test_router.py` fails for any enforced route that breaks this rule.
