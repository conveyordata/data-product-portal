import asyncio

from fastmcp import Client

from app.mcp.mcp import mcp
from tests.factories import DataProductFactory, OutputPortFactory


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


def test_get_output_port_resource(session):
    output_port = OutputPortFactory()

    text = read_mcp_resource(f"output-port://{output_port.id}")

    assert f"# Output port: {output_port.name}" in text
    assert f"**Created:** {output_port.created_on}" in text
    assert f"**Name:** {output_port.data_product.name}" in text
