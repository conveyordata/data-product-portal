"""Tools for retrieving detailed information about data products, output ports, and technical assets."""

from typing import Any
from uuid import UUID

from fastmcp.dependencies import Depends
from sqlalchemy.orm import Session

from app.configuration.domains.schema_response import GetDomainResponse
from app.configuration.domains.service import DomainService
from app.data_products.output_ports.schema_response import GetOutputPortResponse
from app.data_products.output_ports.service import OutputPortService
from app.data_products.schema_response import GetDataProductResponse
from app.data_products.service import DataProductService
from app.data_products.technical_assets.schema_response import (
    GetTechnicalAssetsResponseItem,
)
from app.data_products.technical_assets.service import TechnicalAssetService
from app.mcp.deps import get_mcp_authenticated_user, get_user_db_session
from app.mcp.shapes import data_product_link, output_port_link, team
from app.users.model import User as UserModel


def _id_or_error(value: str, of: str, source: str) -> UUID | dict[str, str]:
    try:
        return UUID(value)
    except ValueError:
        return {"error": f"'{value}' is not the id of {of}. Take the id from {source}."}


def get_data_product_details(
    data_product_id: str,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    id = _id_or_error(
        data_product_id, "a Data Product", "search_data_products or get_current_user"
    )
    if isinstance(id, dict):
        return id
    data_product = GetDataProductResponse.model_validate(
        DataProductService(db).get_data_product(id=id)
    ).model_dump(mode="json")
    return {
        **{
            key: data_product[key]
            for key in ("id", "name", "description", "namespace", "status", "about")
        },
        **{
            key: (data_product[key] or {}).get("name")
            for key in ("domain", "lifecycle")
        },
        "data_product_type": (data_product["type"] or {}).get("name"),
        "link": data_product_link(id),
        "output_ports": [
            {
                "id": str(port.id),
                "name": port.name,
                "access_type": port.access_type.name,
                "link": output_port_link(id, port.id),
            }
            for port in OutputPortService(db).get_output_ports(
                data_product_id=id, user=user
            )
        ],
        "technical_assets": [
            {"id": str(asset.id), "name": asset.name}
            for asset in TechnicalAssetService(
                db
            ).get_technical_assets_for_data_product(id)
        ],
        "team": team(db, id),
    }


def get_output_port_details(
    output_port_id: str,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    id = _id_or_error(output_port_id, "an Output Port", "search_output_ports")
    if isinstance(id, dict):
        return id
    port = OutputPortService(db).get_output_port(id=id, user=user)
    details = GetOutputPortResponse.model_validate(port).model_dump(mode="json")
    data_product = DataProductService(db).get_data_product(id=port.data_product_id)
    return {
        **{
            key: details[key]
            for key in ("id", "name", "description", "namespace", "status", "about")
        },
        **{
            key: (details[key] or {}).get("name")
            for key in ("access_type", "domain", "lifecycle")
        },
        "data_product": data_product.name,
        "data_product_id": str(port.data_product_id),
        "link": output_port_link(port.data_product_id, id),
        "data_product_team": team(db, port.data_product_id),
        "technical_assets": [
            {
                "id": link["technical_asset"]["id"],
                "name": link["technical_asset"]["name"],
                "status": link["status"],
                "configuration": link["technical_asset"].get("configuration"),
            }
            for link in details["technical_asset_links"]
        ],
    }


def get_technical_asset_details(
    technical_asset_id: str,
    db: Session = Depends(get_user_db_session),
) -> dict[str, Any]:
    technical_asset = TechnicalAssetService(db).get_technical_asset_by_id(
        UUID(technical_asset_id)
    )
    return GetTechnicalAssetsResponseItem.model_validate(technical_asset).model_dump()


def get_domain_details(
    domain_id: str, db: Session = Depends(get_user_db_session)
) -> dict[str, Any]:
    domain = DomainService(db).get_domain(
        id=UUID(domain_id),
    )
    return GetDomainResponse.model_validate(domain).model_dump()


def register_detail_tools(mcp) -> None:
    mcp.tool(
        description="""
    Get one Data Product: its description, domain, type, lifecycle, page link,
    the Output Ports it shares, its Technical Assets and its team with their roles.
    Use it for who owns or works on a Data Product, and for what it offers.

    Args:
        data_product_id: UUID from a search result.
    """
    )(get_data_product_details)

    mcp.tool(
        description="""
    Get one Output Port: its description, access type, lifecycle, page link, the Data Product
    it belongs to with that team (who to ask, who approves access), and its Technical Assets
    with their configuration.

    Args:
        output_port_id: id of the Output Port, from search_output_ports or get_data_product_details.
    """
    )(get_output_port_details)

    mcp.tool(
        description="""
    Get full details of a specific technical asset (data output) by its UUID,
    including its type, configuration, and the data product it belongs to.

    Args:
        technical_asset_id: UUID from get_data_product_details.
    """
    )(get_technical_asset_details)

    mcp.tool(
        description="""
    Get details of a specific domain by its UUID, including its name and description.
    Use get_marketplace_overview first to discover available domain IDs.

    Args:
        domain_id: UUID obtained from get_marketplace_overview or search results.
    """
    )(get_domain_details)
