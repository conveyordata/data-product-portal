from fastapi import APIRouter

from .data_product.router import router as data_product_router
from .domain.router import router as domain_router
from .global_.router import router as global_router
from .output_port.router import router as dataset_router

router = APIRouter(tags=["Authorization - Role assignments"])
router.include_router(global_router)
router.include_router(domain_router)
router.include_router(data_product_router)
router.include_router(dataset_router)
