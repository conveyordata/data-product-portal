import uuid
from datetime import datetime
from string import ascii_lowercase, digits

from shortuuid import ShortUUID
from sqlalchemy import UUID, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.auth.device_flows.schema import DeviceFlowStatus
from app.database.database import Base
from app.shared.model import BaseORM, UTCDateTime, utcnow

alphabet = ascii_lowercase + digits
su = ShortUUID(alphabet=alphabet)


def generate_user_code():
    return su.random(length=8).upper()


class DeviceFlow(Base, BaseORM):
    __tablename__ = "device_flows"
    device_code: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_code: Mapped[str] = mapped_column(
        String, default=generate_user_code, nullable=True
    )
    scope: Mapped[str] = mapped_column(String, default="openid", nullable=True)
    interval: Mapped[int] = mapped_column(Integer, default=5, nullable=True)
    expiration: Mapped[int] = mapped_column(Integer, default=1800, nullable=True)
    status: Mapped[DeviceFlowStatus] = mapped_column(
        Enum(DeviceFlowStatus),
        default=DeviceFlowStatus.AUTHORIZATION_PENDING,
        nullable=True,
    )
    client_id: Mapped[str] = mapped_column(String, nullable=True)
    max_expiry: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_checked: Mapped[datetime | None] = mapped_column(
        UTCDateTime(), server_default=utcnow()
    )
    oidc_redirect_uri: Mapped[str | None] = mapped_column(String)
    authz_code: Mapped[str | None] = mapped_column(String)
    authz_state: Mapped[str | None] = mapped_column(String)
    authz_verif: Mapped[str | None] = mapped_column(String)
