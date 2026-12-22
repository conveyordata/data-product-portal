"""Add data product embeddings

Revision ID: 8a1d4c7e2f90
Revises: 5c7e2a91b4d3
Create Date: 2026-11-18 10:00:00.000000

"""

from typing import Sequence, Union
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from pydantic import BaseModel

from app.core.embed.model import get_text_embedding_model

# revision identifiers, used by Alembic.
revision: str = "8a1d4c7e2f90"
down_revision: Union[str, None] = "5c7e2a91b4d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


class SearchItem(BaseModel):
    name: str
    description: str


class SearchDataProduct(BaseModel):
    name: str
    description: str | None
    output_ports: list[SearchItem]
    technical_assets: list[SearchItem]
    about: str | None


def upgrade() -> None:
    # No approximate (HNSW) index on purpose: an HNSW scan only returns up to
    # hnsw.ef_search rows (40 by default) and applies visibility filters afterwards,
    # so search could silently return fewer Data Products than requested. There are
    # few enough Data Products for an exact search over all embeddings to stay fast.
    op.add_column("data_products", sa.Column("embeddings", Vector(384), nullable=True))
    connection = op.get_bind()
    products = sa.table(
        "data_products",
        sa.column("id"),
        sa.column("about"),
        sa.column("embeddings", Vector(384)),
    )
    abstract_products = sa.table(
        "abstract_data_products",
        sa.column("id"),
        sa.column("name"),
        sa.column("description"),
    )
    ports = sa.table(
        "datasets",
        sa.column("data_product_id"),
        sa.column("name"),
        sa.column("description"),
    )
    assets = sa.table(
        "data_outputs",
        sa.column("id"),
        sa.column("owner_id"),
        sa.column("name"),
        sa.column("description"),
    )
    links = sa.table(
        "data_outputs_datasets",
        sa.column("data_output_id"),
        sa.column("status", sa.Enum("APPROVED", name="decisionstatus")),
    )
    product_rows = connection.execute(
        sa.select(
            products.c.id,
            abstract_products.c.name,
            abstract_products.c.description,
            products.c.about,
        ).join(abstract_products, products.c.id == abstract_products.c.id)
    ).all()
    for offset in range(0, len(product_rows), 50):
        batch = product_rows[offset : offset + 50]
        ids = [row.id for row in batch]
        ports_by_product: dict[UUID, list[SearchItem]] = {id_: [] for id_ in ids}
        assets_by_product: dict[UUID, list[SearchItem]] = {id_: [] for id_ in ids}
        for port in connection.execute(
            sa.select(ports).where(ports.c.data_product_id.in_(ids))
        ):
            ports_by_product[port.data_product_id].append(
                SearchItem(name=port.name, description=port.description)
            )
        for asset in connection.execute(
            sa.select(assets).where(
                assets.c.owner_id.in_(ids),
                sa.exists(
                    sa.select(1).where(
                        links.c.data_output_id == assets.c.id,
                        links.c.status == "APPROVED",
                    )
                ),
            )
        ):
            assets_by_product[asset.owner_id].append(
                SearchItem(name=asset.name, description=asset.description)
            )
        inputs = (
            SearchDataProduct(
                name=row.name,
                description=row.description,
                output_ports=ports_by_product[row.id],
                technical_assets=assets_by_product[row.id],
                about=row.about,
            ).model_dump_json()
            for row in batch
        )
        embeddings = get_text_embedding_model().embed(inputs)
        for row, embedding in zip(batch, embeddings, strict=True):
            connection.execute(
                products.update()
                .where(products.c.id == row.id)
                .values(embeddings=embedding.tolist())
            )


def downgrade() -> None:
    op.drop_column("data_products", "embeddings")
