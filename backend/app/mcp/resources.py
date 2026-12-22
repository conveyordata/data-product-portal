"""MCP resources for data products, output ports, and marketplace."""

from typing import Annotated
from uuid import UUID

from fastmcp.dependencies import Depends
from sqlalchemy.orm import Session

from app.authorization.role_assignments.enums import AssignmentFilter
from app.configuration.domains.service import DomainService
from app.data_products.output_ports.schema_response import GetOutputPortResponse
from app.data_products.output_ports.service import OutputPortService
from app.data_products.schema_response import GetDataProductResponse
from app.data_products.service import DataProductService
from app.data_products.technical_assets.service import TechnicalAssetService
from app.database.visibility import visible_ids
from app.mcp.deps import get_mcp_authenticated_user, get_user_db_session
from app.users.model import User as UserModel


def register_resources(mcp) -> None:
    @mcp.resource(
        "data-product://{data_product_id}",
        description="""Get data product as a resource.""",
    )
    def get_data_product_resource(
        data_product_id: str, db: Annotated[Session, Depends(get_user_db_session)]
    ) -> str:
        data_product = DataProductService(db).get_data_product(
            id=UUID(data_product_id),
        )

        if not data_product:
            return f"Error: Data product {data_product_id} not found"

        dp_data = GetDataProductResponse.model_validate(data_product)

        return f"""
# Data Product: {dp_data.name}

**ID:** {dp_data.id}
**Status:** {dp_data.status.value}
**Domain:** {dp_data.domain.name if dp_data.domain else "N/A"}
**Description:** {dp_data.description or "No description available"}

## Metadata
- **Created:** {data_product.created_on}
- **Updated:** {data_product.updated_on or "N/A"}

"""

    @mcp.resource(
        "output-port://{output_port_id}",
        description="""Get output port as a resource.""",
    )
    def get_output_port_resource(
        output_port_id: str,
        db: Annotated[Session, Depends(get_user_db_session)],
        user: Annotated[UserModel, Depends(get_mcp_authenticated_user)],
    ) -> str:
        output_port = OutputPortService(db).get_output_port(
            id=UUID(output_port_id), user=user
        )

        if not output_port:
            return f"Error: Output port {output_port_id} not found"

        ds_data = GetOutputPortResponse.model_validate(output_port)
        data_product_name = (
            output_port.data_product_name
            if visible_ids(db, [output_port.data_product_id])
            else "*redacted*"
        )

        return f"""
# Output port: {ds_data.name}

**ID:** {ds_data.id}
**Status:** {ds_data.status.value}
**Description:** {ds_data.description or "No description available"}

## Metadata
- **Created:** {output_port.created_on}
- **Updated:** {output_port.updated_on or "N/A"}

## Data Product
**ID:** {ds_data.data_product_id}
**Name:** {data_product_name}
"""

    @mcp.resource(
        "marketplace://overview",
        description="""Get marketplace overview as a resource.""",
    )
    def get_marketplace_resource(
        db: Annotated[Session, Depends(get_user_db_session)],
        user: Annotated[UserModel, Depends(get_mcp_authenticated_user)],
    ) -> str:
        all_data_products = DataProductService(db).get_data_products(
            assignment_filter=AssignmentFilter.ALL
        )
        all_output_ports = OutputPortService(db).list_output_ports(
            user=user, assignment_filter=AssignmentFilter.ALL
        )
        all_technical_assets = TechnicalAssetService(db).get_technical_assets()
        all_domains = DomainService(db).get_domains()

        stats = {
            "total_data_products": len(all_data_products),
            "total_output_ports": len(all_output_ports),
            "total_technical_assets": len(all_technical_assets),
            "total_domains": len(all_domains),
        }

        return f"""
# Data Product Portal - Marketplace Overview

## Statistics
- **Data Products:** {stats["total_data_products"]}
- **Output Ports:** {stats["total_output_ports"]}
- **Technical Assets:** {stats["total_technical_assets"]}
- **Domains:** {stats["total_domains"]}
"""
