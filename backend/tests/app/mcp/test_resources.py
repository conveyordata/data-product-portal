import asyncio

from fastmcp import Client

from app.authorization.roles.schema import Scope
from app.core.authz import REDACTION_VALUE
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.output_ports.model import OutputPort
from app.mcp.mcp import mcp
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)


def read_mcp_resource(uri: str) -> str:
    async def read():
        async with Client(mcp) as client:
            return await client.read_resource(uri)

    [content] = asyncio.run(read())
    return content.text


def test_get_data_product_resource(session):
    data_product = DataProductFactory()

    text = read_mcp_resource(f"data-product://{data_product.id}")

    assert f"# Data Product: {data_product.name}" in text
    assert f"**Created:** {data_product.created_on}" in text
    assert "**Updated:** N/A" in text
    assert f"**Status:** {data_product.status.value}\n" in text


def test_get_output_port_resource(session):
    output_port = OutputPortFactory()

    text = read_mcp_resource(f"output-port://{output_port.id}")

    assert f"# Output port: {output_port.name}" in text
    assert f"**Created:** {output_port.created_on}" in text
    assert "**Updated:** N/A" in text
    assert f"**Status:** {output_port.status.value}\n" in text
    assert f"**Name:** {output_port.data_product.name}" in text


def test_get_output_port_resource__redacts_hidden_data_product_name(session):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    output_port = _output_port_of_hidden_data_product()
    DatasetRoleAssignmentFactory(
        output_port=output_port,
        user_id=user.id,
        role_id=RoleFactory(scope=Scope.DATASET).id,
    )

    text = read_mcp_resource(f"output-port://{output_port.id}")

    assert f"**Name:** *{REDACTION_VALUE}*" in text
    assert "Secret product" not in text


def test_get_output_port_resource__shows_hidden_data_product_name_to_member(session):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    output_port = _output_port_of_hidden_data_product()
    DataProductRoleAssignmentFactory(
        data_product_id=output_port.data_product_id,
        identity_id=user.id,
        role=RoleFactory(scope=Scope.DATA_PRODUCT),
    )

    text = read_mcp_resource(f"output-port://{output_port.id}")

    assert "**Name:** Secret product" in text


def _output_port_of_hidden_data_product() -> OutputPort:
    return OutputPortFactory(
        data_product=DataProductFactory(
            name="Secret product", visibility=DataProductVisibility.HIDDEN
        ),
        access_function=OutputPortAccessFunction.PRIVATE,
    )
