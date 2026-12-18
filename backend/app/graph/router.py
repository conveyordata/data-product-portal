from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.database.deps import DbSession
from app.graph.graph import Graph
from app.graph.service import GraphService

router = APIRouter(tags=["Graph"])


@router.get("/v2/graph")
def get_graph_data(
    db: DbSession,
    output_port_nodes_enabled: bool = False,
    exploration_nodes_enabled: bool = False,
    data_product_type_ids: Annotated[list[UUID] | None, Query()] = None,
) -> Graph:
    return GraphService(db).get_graph_data(
        exploration_nodes_enabled=exploration_nodes_enabled,
        output_port_nodes_enabled=output_port_nodes_enabled,
        data_product_type_ids=data_product_type_ids,
    )
