import pytest
from fastapi import HTTPException

from app.authorization.roles.schema import Scope
from app.core.authz import REDACTION_VALUE
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.service import OutputPortService
from app.mcp.details import (
    get_data_product_details,
    get_domain_details,
    get_output_port_details,
    get_technical_asset_details,
)
from app.mcp.search import (
    get_consuming_products,
    search_data_products,
    search_output_ports,
    universal_search,
)
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DataProductTypeFactory,
    DomainFactory,
    GroupFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
    UserFactory,
)
from tests.session_util import as_user


def test_search_output_ports(session):
    ds1 = OutputPortFactory(name="Customer Data")
    ds2 = OutputPortFactory(name="Sales Data")
    with as_user(session, UserFactory().id):
        OutputPortService(db=session).recalculate_search_for_all_output_ports()
        result = search_output_ports(query="Data", db=session)

    assert "output_ports" in result
    assert result["count"] >= 2
    returned_names = {op["name"] for op in result["output_ports"]}
    assert ds1.name in returned_names
    assert ds2.name in returned_names


def test_search_output_ports_no_query(session):
    OutputPortFactory(name="Customer Data")
    with as_user(session, UserFactory().id):
        OutputPortService(db=session).recalculate_search_for_all_output_ports()
        result = search_output_ports(query=None, db=session)

    assert "output_ports" in result
    assert result["count"] == 1


def test_get_data_product_details(session):
    dp = DataProductFactory()
    user = UserFactory()
    with as_user(session, user.id):
        result = get_data_product_details(data_product_id=str(dp.id), db=session)
    assert result["id"] == str(dp.id)


def test_get_output_port_details(session):
    ds = OutputPortFactory()
    user = UserFactory()
    with as_user(session, user.id):
        result = get_output_port_details(output_port_id=str(ds.id), db=session)
    assert result["id"] == str(ds.id)


def test_get_technical_asset_details(session):
    ta = TechnicalAssetFactory()
    user = UserFactory()
    with as_user(session, user.id):
        result = get_technical_asset_details(technical_asset_id=str(ta.id), db=session)
    assert result["id"] == ta.id


def test_get_domain_details(session):
    domain = DomainFactory()
    user = UserFactory()
    with as_user(session, user.id):
        result = get_domain_details(domain_id=str(domain.id), db=session)
    assert result["id"] == domain.id


def test_search_data_products(session):
    dp1 = DataProductFactory(name="Alpha Product", description="alpha description")
    dp2 = DataProductFactory(name="Beta Product", description="beta description")

    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(query="Alpha", db=session)

    assert "data_products" in result
    assert result["count"] == 1
    returned_names = {dp["name"] for dp in result["data_products"]}
    assert dp1.name in returned_names
    assert dp2.name not in returned_names


def test_search_data_products_no_query(session):
    DataProductFactory()
    DataProductFactory()

    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(query=None, db=session)

    assert "data_products" in result
    assert result["count"] >= 2


def test_search_data_products_by_domain(session):
    domain = DomainFactory()
    dp_in_domain = DataProductFactory(domain=domain)
    DataProductFactory()  # different domain

    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(domain_id=str(domain.id), db=session)

    assert "data_products" in result
    returned_ids = {dp["id"] for dp in result["data_products"]}
    assert str(dp_in_domain.id) in returned_ids
    assert result["count"] == 1


def test_search_data_products_by_status(session):
    from app.data_products.status import AbstractDataProductStatus

    active_dp = DataProductFactory(status=AbstractDataProductStatus.ACTIVE.value)
    DataProductFactory(status=AbstractDataProductStatus.PENDING.value)

    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(
            status=AbstractDataProductStatus.ACTIVE.value, db=session
        )

    assert "data_products" in result
    returned_ids = {dp["id"] for dp in result["data_products"]}
    assert str(active_dp.id) in returned_ids
    for dp in result["data_products"]:
        assert dp["status"] == "active"


def test_search_data_products_limit(session):
    for _ in range(5):
        DataProductFactory()

    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(query=None, limit=2, db=session)

    assert result["count"] <= 2
    assert len(result["data_products"]) <= 2


def test_search_data_products_filters_applied(session):
    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(
            query="test", domain_id=None, status="active", db=session
        )

    assert result["filters_applied"]["query"] == "test"
    assert result["filters_applied"]["domain_id"] is None
    assert result["filters_applied"]["status"] == "active"


def test_search_data_products__filters_out_hidden(session):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    dp1 = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    role = RoleFactory(
        scope=Scope.DATA_PRODUCT,
        permissions=[AuthorizationAction.DATA_PRODUCT__REQUEST_OUTPUT_PORT_ACCESS],
    )
    DataProductRoleAssignmentFactory(data_product=dp1, identity=user, role=role)
    with as_user(session, user.id):
        result = search_data_products(db=session)

    assert len(result["data_products"]) == 1
    assert result["data_products"][0]["id"] == str(dp1.id)


def test_search_data_products_matches_description(session):
    dp = DataProductFactory(name="IrrelevantName", description="unique_needle_xyz")
    DataProductFactory(name="OtherProduct", description="something else")

    user = UserFactory()
    with as_user(session, user.id):
        result = search_data_products(query="unique_needle_xyz", db=session)

    assert result["count"] == 1
    assert result["data_products"][0]["id"] == str(dp.id)


def test_universal_search(session):
    dp = DataProductFactory(name="IrrelevantName", description="unique_needle_xyz")

    user = UserFactory()
    with as_user(session, user.id):
        result = universal_search(query="", db=session)
    assert result["total_count"] == 2
    assert dp.id == result["results"]["data_products"][0]["id"]
    assert dp.domain.id == result["results"]["domains"][0]["id"]


def test_get_technical_asset_details__hidden_data_product_without_access(session):
    asset = TechnicalAssetFactory(
        owner=DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    )

    with (
        as_user(session, UserFactory().id),
        pytest.raises(HTTPException, match="Technical asset not found"),
    ):
        get_technical_asset_details(technical_asset_id=str(asset.id), db=session)


@pytest.mark.parametrize(
    ("query", "expected_names"), [("needle", ["needle visible"]), ("zzz", [])]
)
def test_universal_search__technical_asset_of_hidden_data_product(
    session, query, expected_names
):
    TechnicalAssetFactory(name="needle visible")
    TechnicalAssetFactory(
        name="needle hidden",
        owner=DataProductFactory(visibility=DataProductVisibility.HIDDEN),
    )

    with as_user(session, UserFactory().id):
        result = universal_search(
            query=query, entity_types=["technical_assets"], db=session
        )

    assert [
        asset.name for asset in result["results"]["technical_assets"]
    ] == expected_names


def test_get_consuming_products__redacts_hidden_data_products(session):
    user = UserFactory()
    output_port = OutputPortFactory()
    visible = DataProductFactory()
    hidden = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    for consumer in (visible, hidden):
        InputPortFactory(
            output_port=output_port, consuming_abstract_data_product=consumer
        )

    with as_user(session, user.id):
        result = get_consuming_products(
            output_port_id=str(output_port.id),
            data_product_id=str(output_port.data_product_id),
            db=session,
            user=user,
        )

    consumers = result["consuming_data_products"]
    assert {c["id"]: c["name"] for c in consumers} == {
        str(visible.id): visible.name,
        str(hidden.id): REDACTION_VALUE,
    }


def test_get_data_product_details__lists_what_it_shares_and_its_team(session):
    owner = UserFactory(first_name="Ann", last_name="Owner")
    dp = DataProductFactory(type=DataProductTypeFactory(name="Exploration"))
    DataProductRoleAssignmentFactory(
        data_product=dp,
        identity=owner,
        role=RoleFactory(scope=Scope.DATA_PRODUCT, name="Steward"),
    )
    DataProductRoleAssignmentFactory(
        data_product=dp,
        identity=GroupFactory(display_name="Finance Data"),
        role=RoleFactory(scope=Scope.DATA_PRODUCT, name="Data owner"),
    )
    port = OutputPortFactory(data_product=dp, name="Weekly KPIs")
    asset = TechnicalAssetFactory(owner=dp, name="kpi_table")

    with as_user(session, owner.id):
        result = get_data_product_details(data_product_id=str(dp.id), db=session)

    assert result["link"] == f"/studio/{dp.id}"
    assert result["data_product_type"] == "Exploration"
    assert "type" not in result
    assert result["output_ports"] == [
        {
            "id": str(port.id),
            "name": "Weekly KPIs",
            "access_type": port.access_type.name,
            "link": f"/marketplace/{dp.id}/datasets/{port.id}",
        }
    ]
    assert [a["name"] for a in result["technical_assets"]] == [asset.name]
    assert sorted(result["team"], key=lambda m: m["name"]) == [
        {"name": "Ann Owner", "email": owner.email, "role": "Steward"},
        {"name": "Finance Data", "kind": "group", "role": "Data owner"},
    ]


def test_get_output_port_details__names_its_data_product_and_team(session):
    owner = UserFactory(first_name="Ann", last_name="Owner")
    dp = DataProductFactory(name="Sales model")
    DataProductRoleAssignmentFactory(
        data_product=dp,
        identity=owner,
        role=RoleFactory(scope=Scope.DATA_PRODUCT, name="Steward"),
    )
    port = OutputPortFactory(data_product=dp)

    with as_user(session, owner.id):
        result = get_output_port_details(output_port_id=str(port.id), db=session)

    assert result["data_product"] == "Sales model"
    assert result["link"] == f"/marketplace/{dp.id}/datasets/{port.id}"
    assert result["data_product_team"] == [
        {"name": "Ann Owner", "email": owner.email, "role": "Steward"}
    ]


def test_search_output_ports__short_named_items_with_a_link(session):
    port = OutputPortFactory(name="Sales performance")
    with as_user(session, UserFactory().id):
        OutputPortService(db=session).recalculate_search_for_all_output_ports()
        item = search_output_ports(query="sales", db=session)["output_ports"][0]

    assert item["link"] == f"/marketplace/{port.data_product_id}/datasets/{port.id}"
    assert not any(isinstance(value, (dict, list)) for value in item.values())


def test_search_data_products__matches_every_word_anywhere(session):
    churn = DataProductFactory(
        name="Customer Churn Prediction", description="Who leaves us"
    )
    DataProductFactory(name="Customer Segments", description="Groups")

    with as_user(session, UserFactory().id):
        result = search_data_products(query="churn customers", db=session)

    assert [dp["name"] for dp in result["data_products"]] == [churn.name]
    assert result["data_products"][0]["link"] == f"/studio/{churn.id}"


def test_get_data_product_details__says_what_id_it_needs(session):
    with as_user(session, UserFactory().id):
        result = get_data_product_details(data_product_id="Sales model", db=session)

    assert "search_data_products" in result["error"]
