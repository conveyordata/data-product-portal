"""Search and discovery tools for data products, output ports, domains, and technical assets."""

from typing import Any, Optional, Sequence
from uuid import UUID

from fastmcp.dependencies import Depends
from sqlalchemy.orm import Session

from app.authorization.role_assignments.enums import AssignmentFilter
from app.configuration.domains.service import DomainService
from app.data_products.output_ports.input_ports.service import InputPortService
from app.data_products.output_ports.service import OutputPortService
from app.data_products.schema_response import GetDataProductsResponseItem
from app.data_products.service import DataProductService
from app.data_products.technical_assets.schema_response import (
    GetTechnicalAssetsResponseItem,
)
from app.data_products.technical_assets.service import TechnicalAssetService
from app.mcp.deps import get_mcp_authenticated_user, get_user_db_session
from app.mcp.shapes import data_product_item, output_port_item
from app.search_output_ports.schema_response import SearchOutputPortsResponseItem
from app.users.model import User as UserModel


def universal_search(
    query: str,
    entity_types: Sequence[str] = (),
    limit: int = 10,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    results: dict[str, Any] = {
        "query": query,
        "results": {},
        "total_count": 0,
    }
    total_count = 0
    search_types = entity_types or [
        "data_products",
        "output_ports",
        "technical_assets",
        "domains",
    ]
    query_results = {}
    if "data_products" in search_types:
        all_data_products = DataProductService(db).get_data_products(
            current_user=user,
            assignment_filter=AssignmentFilter.ALL,
        )
        filtered_data_products = []
        for dp in all_data_products:
            if query.lower() in dp.name.lower() or (
                dp.description and query.lower() in dp.description.lower()
            ):
                filtered_data_products.append(
                    GetDataProductsResponseItem.model_validate(dp)
                )
                if len(filtered_data_products) >= limit:
                    break

        result_data_products = [
            GetDataProductsResponseItem.model_validate(dp).model_dump()
            for dp in filtered_data_products
        ]
        query_results.update({"data_products": result_data_products})
        total_count += len(filtered_data_products)

    if "output_ports" in search_types:
        all_output_ports = OutputPortService(db).search_output_ports(
            query=None,
            limit=1000,
            user=user,
            assignment_filter=AssignmentFilter.ALL,
        )
        filtered_output_ports = []
        for ds in all_output_ports:
            if query.lower() in ds.name.lower() or (
                ds.description and query.lower() in ds.description.lower()
            ):
                filtered_output_ports.append(ds)
                if len(filtered_output_ports) >= limit:
                    break

        result_datasets = [
            SearchOutputPortsResponseItem.model_validate(op).model_dump()
            for op in filtered_output_ports
        ]
        query_results.update({"output_ports": result_datasets})
        total_count += len(filtered_output_ports)

    if "technical_assets" in search_types:
        all_technical_assets = TechnicalAssetService(db).get_technical_assets()
        filtered_technical_assets = []
        for do in all_technical_assets:
            if query.lower() in do.name.lower() or (
                do.description and query.lower() in do.description.lower()
            ):
                filtered_technical_assets.append(do)
                if len(filtered_technical_assets) >= limit:
                    break

        query_results.update(
            {
                "technical_assets": [
                    GetTechnicalAssetsResponseItem.model_validate(do)
                    for do in filtered_technical_assets
                ]
            }
        )
        total_count += len(filtered_technical_assets)

    if "domains" in search_types:
        from app.configuration.domains.schema_response import GetDomainsItem

        all_domains = DomainService(db).get_domains()
        filtered_domains = []
        for domain in all_domains:
            if query.lower() in domain.name.lower() or (
                domain.description and query.lower() in domain.description.lower()
            ):
                filtered_domains.append(domain)
                if len(filtered_domains) >= limit:
                    break

        result_domains = [
            GetDomainsItem.model_validate(domain).model_dump()
            for domain in filtered_domains
        ]
        query_results.update({"domains": result_domains})
        total_count += len(filtered_domains)
    results["total_count"] = total_count
    results["results"] = query_results
    return results


def search_data_products(
    query: Optional[str] = None,
    domain_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 20,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    all_data_products = DataProductService(db).get_data_products(
        current_user=user,
        assignment_filter=AssignmentFilter.ALL,
    )
    words = [word.rstrip("s") for word in (query or "").lower().split()]
    filtered_data_products = []
    for dp in all_data_products:
        text = f"{dp.name} {dp.description or ''}".lower()
        if not all(word in text for word in words):
            continue
        if domain_id and str(dp.domain_id) != domain_id:
            continue
        if status and dp.status != status:
            continue
        filtered_data_products.append(dp)
        if len(filtered_data_products) >= limit:
            break
    return {
        "data_products": [
            data_product_item(dp) | {"status": dp.status}
            for dp in filtered_data_products
        ],
        "count": len(filtered_data_products),
        "filters_applied": {
            "query": query,
            "domain_id": domain_id,
            "status": status,
        },
    }


def get_consuming_products(
    output_port_id: str,
    data_product_id: str,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    """List the Data Products and Explorations that consume an Output Port, that is, who uses its data.

    Args:
        output_port_id: id of the Output Port, from search_output_ports.
        data_product_id: data_product_id of that same Output Port, in the same search result.
    """
    consuming_products = InputPortService(db).get_consuming_data_products(
        user, UUID(output_port_id), UUID(data_product_id)
    )
    return {
        "output_port_id": output_port_id,
        "consuming_data_products": [
            {
                "id": str(ip.consuming_abstract_data_product_id),
                **ip.consuming_abstract_data_product.model_dump(
                    include={"name", "namespace"}
                ),
            }
            for ip in consuming_products
        ],
    }


def search_output_ports(
    query: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    all_output_ports = OutputPortService(db).search_output_ports(
        query=query,
        user=user,
        limit=limit,
        assignment_filter=AssignmentFilter.ALL,
    )
    return {
        "output_ports": [output_port_item(port) for port in all_output_ports],
        "count": len(all_output_ports),
        "filters_applied": {
            "query": query,
        },
    }


def register_search_tools(mcp) -> None:
    mcp.tool(
        description="""
Search across data products, output ports, technical assets, and domains in a single call.
Use this only when the user hasn't specified what type of entity they're looking for.
For output ports specifically, always prefer search_output_ports — it uses semantic search and returns richer metadata.
To get the data product details for output ports, you can use the get_data_product_details function with the data_product_id.
Args:
    query: Search query string
    entity_types: Filter to specific types. Valid values: 'data_products', 'output_ports',
                  'technical_assets', 'domains'. Leave empty to search all types.
    limit: Maximum number of results per entity type
"""
    )(universal_search)

    mcp.tool(
        description="""
    Search and filter data products. Only use this when the user explicitly asks to find a data product.
    For general data discovery, prefer search_output_ports instead.

    A data product is a container owned by a team, grouping related output ports and technical assets.
    To explore what a data product contains, follow up with get_data_product_details.

    Args:
        query: Keyword search on name and description. Leave empty to list all data products.
        domain_id: UUID of the domain to filter by — use get_marketplace_overview to list available domains.
        status: Lifecycle state. Common values: 'active', 'pending', 'archived'.
        limit: Maximum number of results to return.
    """
    )(search_data_products)

    mcp.tool(get_consuming_products)

    mcp.tool(
        description="""
    Find data: search Output Ports by topic, name or description, best match first.
    Use it for any question about finding data, unless the user asks for a Data Product.
    An Output Port is how a Data Product shares its data with consumers.
    Each result has its Data Product, access type, quality status, number of consumers and the page link.
    Next: get_output_port_details for its owners and Technical Assets, propose_access_request to get access.

    Args:
        query: the topic in the user's words. Leave empty to list Output Ports.
        limit: maximum number of results.
    """
    )(search_output_ports)
