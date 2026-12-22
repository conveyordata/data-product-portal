from tests import test_session

from .access_duration import AccessDurationFactory
from .access_mode import AccessModeFactory, DefaultAccessModeFactory
from .access_mode import fake as access_mode_fake
from .admin_elevation import AdminElevationFactory
from .announcement import AnnouncementFactory
from .data_product import DataProductFactory
from .data_product import fake as data_product_fake
from .data_product_setting import DataProductSettingFactory
from .data_product_setting_value import DataProductSettingValueFactory
from .data_product_type import DataProductTypeFactory
from .data_quality_summary import DataQualitySummaryFactory
from .device_flow import DeviceFlowFactory
from .domain import DomainFactory
from .env_platform_config import EnvPlatformConfigFactory
from .env_platform_service_config import EnvPlatformServiceConfigFactory
from .environment import EnvironmentFactory
from .environment import fake as environment_fake
from .event import EventFactory
from .exploration import ExplorationFactory
from .governance import (
    GovernanceCheckResultFactory,
    GovernanceEvaluationFactory,
    GovernanceEvaluationFailureFactory,
    GovernanceOutputPortObservationFactory,
    GovernanceResourceReferenceFactory,
)
from .governance_run import GovernanceRunFactory
from .group import GroupFactory, GroupMembershipFactory
from .input_port import InputPortFactory
from .input_port_request import InputPortRequestFactory
from .lifecycle import LifecycleFactory
from .machine_user import MachineUserFactory
from .notification import NotificationFactory
from .output_port import OutputPortFactory
from .output_port import fake as dataset_fake
from .output_port_access_type import OutputPortAccessTypeFactory
from .output_port_query_stats_daily import OutputPortQueryStatsFactory
from .platform import PlatformFactory
from .platform import fake as platform_fake
from .platform_service import PlatformServiceFactory
from .platform_service_config import PlatformServiceConfigFactory
from .role import RoleFactory
from .role_assignment_data_product import DataProductRoleAssignmentFactory
from .role_assignment_dataset import DatasetRoleAssignmentFactory
from .role_assignment_domain import DomainRoleAssignmentFactory
from .role_assignment_global import GlobalRoleAssignmentFactory
from .tags import TagFactory
from .technical_asset import TechnicalAssetFactory
from .technical_asset_access_mode import TechnicalAssetAccessModeFactory
from .technical_asset_configuration import (
    SizingConfigurationFactory,
    SizingTechnicalAssetConfigurationFactory,
    TechnicalAssetConfigurationFactory,
)
from .technical_asset_output_ports import TechnicalAssetOutputPortAssociationFactory
from .technical_asset_type_allowed_consumers import (
    TechnicalAssetTypeAllowedConsumersFactory,
)
from .theme_settings import ThemeSettingsFactory
from .user import UserFactory
from .user import fake as user_fake

_fakes_with_unique = [
    access_mode_fake,
    data_product_fake,
    dataset_fake,
    environment_fake,
    platform_fake,
    user_fake,
]


def reset_unique_fakers() -> None:
    """Reset the unique word pools of all Faker instances used by factories.

    Must be called between tests to prevent UniquenessException when Faker's
    word vocabulary is exhausted across the full test suite.
    """
    for fake in _fakes_with_unique:
        fake.unique.clear()


factories = [
    AccessModeFactory,
    AdminElevationFactory,
    DefaultAccessModeFactory,
    AnnouncementFactory,
    AccessDurationFactory,
    TechnicalAssetOutputPortAssociationFactory,
    DataProductFactory,
    DataProductSettingFactory,
    DataProductSettingValueFactory,
    DataProductTypeFactory,
    DataQualitySummaryFactory,
    InputPortFactory,
    InputPortRequestFactory,
    DataProductRoleAssignmentFactory,
    OutputPortFactory,
    OutputPortAccessTypeFactory,
    OutputPortQueryStatsFactory,
    DatasetRoleAssignmentFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    EnvPlatformConfigFactory,
    EnvPlatformServiceConfigFactory,
    EnvironmentFactory,
    EventFactory,
    GlobalRoleAssignmentFactory,
    GovernanceCheckResultFactory,
    GovernanceEvaluationFactory,
    GovernanceEvaluationFailureFactory,
    GovernanceOutputPortObservationFactory,
    GovernanceResourceReferenceFactory,
    GovernanceRunFactory,
    LifecycleFactory,
    PlatformFactory,
    PlatformServiceFactory,
    PlatformServiceConfigFactory,
    RoleFactory,
    TechnicalAssetConfigurationFactory,
    SizingTechnicalAssetConfigurationFactory,
    SizingConfigurationFactory,
    TagFactory,
    UserFactory,
    TechnicalAssetFactory,
    ThemeSettingsFactory,
    NotificationFactory,
    ExplorationFactory,
    TechnicalAssetAccessModeFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    DeviceFlowFactory,
    GroupFactory,
    GroupMembershipFactory,
    MachineUserFactory,
]

for factory_model in factories:
    factory_model._meta.sqlalchemy_session = test_session  # type: ignore
    factory_model._meta.sqlalchemy_session_persistence = "commit"  # type: ignore
