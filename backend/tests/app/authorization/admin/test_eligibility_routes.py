from app.main import app

ELIGIBILITY_AREAS = (
    "/api/v2/authz/roles",
    "/api/v2/authz/role_assignments/global",
    "/api/v2/groups",
)

GUARDED = {
    "POST /api/v2/authz/roles",
    "PUT /api/v2/authz/roles/{id}",
    "DELETE /api/v2/authz/roles/{id}",
    "POST /api/v2/authz/role_assignments/global",
    "DELETE /api/v2/authz/role_assignments/global/{id}",
    "POST /api/v2/authz/role_assignments/global/{id}/decide",
    "PUT /api/v2/authz/role_assignments/global/{id}/role",
    "DELETE /api/v2/groups/{id}",
    "DELETE /api/v2/groups/batch",
    "POST /api/v2/groups/{id}/members",
    "PUT /api/v2/groups/{id}/members",
    "DELETE /api/v2/groups/{id}/members",
}

CANNOT_CHANGE_ELIGIBILITY = {
    "POST /api/v2/groups",
    "POST /api/v2/groups/batch",
    "PUT /api/v2/groups/{id}",
}


class TestEligibilityRoutes:
    def test_ensure_may_change_eligibility__covers_every_write_route(self):
        write_routes = {
            f"{method.upper()} {path}"
            for path, operations in app.openapi()["paths"].items()
            if path.startswith(ELIGIBILITY_AREAS)
            for method in operations
            if method != "get"
        }

        assert write_routes == GUARDED | CANNOT_CHANGE_ELIGIBILITY, (
            "A write route was added or removed. If it can change who may become "
            "admin, call AdminService.ensure_may_change_eligibility in its service, "
            "add a test that a non-admin gets a 403, and list it in GUARDED; "
            "otherwise list it in CANNOT_CHANGE_ELIGIBILITY."
        )
