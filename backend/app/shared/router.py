from fastapi import APIRouter, Security

from app.authorization.admin.router import router as admin
from app.authorization.role_assignments.router import router as role_assignment
from app.authorization.roles.router import router as role
from app.authorization.router import router as authorization
from app.configuration.access_durations.router import router as access_duration
from app.configuration.access_modes.router import (
    router as access_modes,
)
from app.configuration.allowed_consumers.router import (
    router as allowed_consumers,
)
from app.configuration.data_product_lifecycles.router import (
    router as data_product_lifecycle,
)
from app.configuration.data_product_settings.router import (
    router as data_product_setting,
)
from app.configuration.data_product_types.router import router as data_product_type
from app.configuration.domains.router import router as domain
from app.configuration.environments.router import router as environment
from app.configuration.output_port_access_types.router import (
    router as output_port_access_type,
)
from app.configuration.platforms.router import router as platform
from app.configuration.tags.router import router as tag
from app.configuration.theme_settings.router import router as theme_settings
from app.core.auth.auth import api_key_authenticated
from app.core.config.env_var_parser import get_boolean_variable
from app.data_products.governance.router import router as governance
from app.data_products.output_port_technical_assets_link.router import (
    router as technical_asset_output_port,
)
from app.data_products.output_ports.input_ports.router import (
    router as data_product_dataset,
)
from app.data_products.output_ports.router import output_ports_router
from app.data_products.output_ports.router import router as dataset
from app.data_products.router import router as data_product
from app.data_products.technical_assets.router import router as technical_assets
from app.explorations.router import router as exploration
from app.graph.router import router as graph
from app.groups.router import router as group
from app.identities.router import router as identity
from app.machine_users.router import router as machine_user
from app.resource_names.router import router as resource_name
from app.search_data_products.router import router as search_data_products
from app.technical_asset_configuration.router import router as plugin
from app.users.notifications.router import router as notification
from app.users.router import router as user

router = (
    APIRouter(dependencies=[Security(api_key_authenticated)])
    if get_boolean_variable("OIDC_ENABLED", False)
    else APIRouter()
)

router.include_router(authorization)
router.include_router(search_data_products)
router.include_router(output_ports_router)
router.include_router(dataset)
router.include_router(data_product)
router.include_router(governance)
router.include_router(data_product_type)
router.include_router(data_product_lifecycle)
router.include_router(output_port_access_type)
router.include_router(data_product_setting)
router.include_router(access_modes)
router.include_router(allowed_consumers)
router.include_router(data_product_dataset)
router.include_router(technical_asset_output_port)
router.include_router(technical_assets)
router.include_router(domain)
router.include_router(environment)
router.include_router(platform)
router.include_router(tag)
router.include_router(user)
router.include_router(role)
router.include_router(admin)
router.include_router(role_assignment)
router.include_router(theme_settings)
router.include_router(graph)
router.include_router(notification)
router.include_router(resource_name)
router.include_router(plugin)
router.include_router(exploration)
router.include_router(access_duration)
router.include_router(group)
router.include_router(machine_user)
router.include_router(identity)
