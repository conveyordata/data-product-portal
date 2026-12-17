from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

API_VERSION = (Path(__file__).parent.parent / "VERSION").read_text().strip()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_SERVER: str
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT_SECONDS: int = 5
    DB_POOL_RECYCLE_SECONDS: int = 1800
    DB_POOL_PRE_PING: bool = True
    DB_CONNECT_TIMEOUT_SECONDS: int = 5

    HOST: str

    # Other
    CORS_ALLOWED_ORIGINS: str = ""
    AWS_DEFAULT_REGION: str = "eu-west-1"
    AWS_DEFAULT_PROFILE: Optional[str] = None
    PORTAL_API_KEY: Optional[str] = None

    # OIDC Configuration
    OIDC_ENABLED: bool = False
    OIDC_CLIENT_ID: Optional[str] = None
    OIDC_CLIENT_SECRET: Optional[str] = None
    OIDC_AUTHORITY: Optional[str] = None
    OIDC_REDIRECT_URI: Optional[str] = None
    OIDC_AUDIENCE: Optional[str] = None

    MCP_BASE_URL: Optional[str] = None
    MCP_AUTH_REDIRECT_URIS: list[str] = []
    MCP_STATELESS_HTTP: bool = True

    # Default username when oidc is disabled
    DEFAULT_USERNAME: str = "john.scientist@pharma.com"

    # Conveyor
    CONVEYOR_API_KEY: Optional[str] = None
    CONVEYOR_SECRET: Optional[str] = None

    # Infrastructure
    ENVIRONMENT_CONTEXT: Optional[str] = None
    WEBHOOK_V2_URL: Optional[str] = None
    # This setting enables extra events to be triggered when a Technical Asset is added or removed from an Output Port
    # This can be used when migrating infra, or when roles are not properly supported by your infrastructure
    WEBHOOK_V2_TECHNICAL_ASSET_OUTPUT_PORT_LINKS_TRIGGER_INPUT_PORT_EVENTS: bool = False

    # Email templating and SMTP settings
    PORTAL_NAME: str = "Data Product Portal"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_NO_LOGIN: bool = False
    SMTP_USERNAME: str = "admin"
    SMTP_PASSWORD: str = ""
    FROM_MAIL_ADDRESS: str = "noreply@dataproductportal.com"
    CORPORATION: str = "Dataminded"
    EMAIL_BUTTON_COLOR: str = "#3B9672"

    # Authorizer
    AUTHORIZER_CACHE_SIZE: int = 128
    AUTHORIZER_STARTUP_SYNC: bool = True
    AUTHORIZER_AUTOLOAD_ENABLED: bool = True
    AUTHORIZER_AUTOLOAD_INTERVAL: int = 30  # seconds

    # Namespace validation
    NAMESPACE_MAX_LENGTH: int = 64

    DISABLED_AWS: bool = False
    POSTHOG_API_KEY: str = "phc_NDxOG0gXQtkPItPFJXLOAQhLmbZw7v0SbIQesSWO4gc"
    POSTHOG_HOST: str = "https://eu.i.posthog.com"
    POSTHOG_ENABLED: bool = True

    SLOW_QUERY_LOGGING_ENABLED: bool = False
    SLOW_QUERY_THRESHOLD: float = 0.5

    # Device flow cleanup buffer in minutes
    DEVICE_CODE_FLOW_EXPIRY_MINUTES: int = 30

    OPENTELEMETRY_TRACES_ENABLED: bool = False
    OPENTELEMETRY_TRACES_ENDPOINT: str = "http://localhost:4317"
    OPENTELEMETRY_TRACES_ENDPOINT_INSECURE: bool = True
    OPENTELEMETRY_TRACES_SERVICE_NAME: str = "dataproductportal"

    ENABLED_PLUGINS: list[str] = [
        "ConveyorPlugin",
        "GlueTechnicalAssetConfiguration",
        "S3TechnicalAssetConfiguration",
        "DatabricksTechnicalAssetConfiguration",
        "RedshiftTechnicalAssetConfiguration",
    ]

    GITHUB_ORG: str = ""

    # Assistant, not available unless both a key and a model are set.
    # Works with any provider that offers an OpenAI-compatible chat completions API.
    ASSISTANT_API_KEY: Optional[str] = None
    ASSISTANT_MODEL: Optional[str] = None
    ASSISTANT_MODELS: list[str] = []
    ASSISTANT_PROVIDER_MODELS: bool = False
    ASSISTANT_TRACE_CONTENT: bool = False
    ASSISTANT_BASE_URL: str = "https://openrouter.ai/api/v1"
    ASSISTANT_REASONING_EFFORT: Optional[str] = None
    ASSISTANT_TIMEOUT_SECONDS: int = 60
    ASSISTANT_QUESTIONS_PER_HOUR: int = 30
    DOCS_DIR: str = "../docs/docs"
    GLOSSARY_FILE: str = "../CONTEXT.md"
    DOCS_URL: str = "https://docs.dataproductportal.com/docs"

    AWS_SESSION_DURATION: int = 900

    # Frontend hosting
    SERVE_FRONTEND: bool = False
    FRONTEND_DIST_DIR: str = ""

    TIME_BOUND_ACCESS_ENABLED: bool = True
    EXPIRING_SOON_THRESHOLD_DAYS: int = 14

    MAX_ITEMS_PER_BATCH_REQUEST: int = 50


class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LoggerConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    LOG_LEVEL: LogLevel = LogLevel.INFO
    LOG_CONFIG_FILE: str = "log_config.json"
    LOGGING_DIRECTORY: str = "/var/log"
    SCARF_NO_ANALYTICS: bool = False
    DO_NOT_TRACK: bool = False
    SANDBOX: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
