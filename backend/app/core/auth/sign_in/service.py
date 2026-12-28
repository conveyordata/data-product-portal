from collections.abc import Sequence
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth.oidc import OIDCIdentity, normalized_address
from app.core.auth.sign_in.enums import IdentitySource
from app.core.auth.sign_in.exceptions import SignInRefusedError, UserDeactivatedError
from app.core.logging import logger
from app.settings import settings
from app.users.model import User as UserModel
from app.users.model import lock_user_email
from app.users.schema_request import UserCreate


@dataclass(frozen=True)
class _SignIn:
    subject: str
    identity: OIDCIdentity
    source: IdentitySource
    email_verified: bool

    @property
    def email(self) -> str:
        return self.identity.email

    @property
    def may_link(self) -> bool:
        return self.email_verified

    @property
    def may_use_email(self) -> bool:
        return self.email_verified or self.source != IdentitySource.USERINFO


class SignInService:
    def __init__(self, db: Session):
        self.db = db

    def sign_in(
        self,
        subject: str,
        identity: OIDCIdentity,
        source: IdentitySource,
        claims: dict,
    ) -> UserModel:
        sign_in = _SignIn(
            subject,
            identity,
            source,
            self._email_verified(identity.email, source, claims),
        )
        try:
            return self._sign_in_once(sign_in)
        except IntegrityError:
            return self._sign_in_once(sign_in)

    @staticmethod
    def _email_verified(email: str, source: IdentitySource, claims: dict) -> bool:
        if source == IdentitySource.NO_OIDC or settings.OIDC_TRUST_UNVERIFIED_EMAIL:
            return True
        verified = claims.get("email_verified")
        if verified is not True and verified != "true":
            return False
        verified_email = normalized_address(claims.get("email"))
        return verified_email is not None and SignInService._same_email(
            verified_email, email
        )

    def _sign_in_once(self, sign_in: _SignIn) -> UserModel:
        with self.db.begin_nested():
            user = self._resolve(sign_in)
            if user.deactivated_at is not None:
                raise UserDeactivatedError
            self.db.flush()
        return user

    def _resolve(self, sign_in: _SignIn) -> UserModel:
        user = self._user_by_subject(sign_in.subject)
        if user and self._same_email(user.email, sign_in.email):
            return self._copy_names(user, sign_in.identity)
        lock_user_email(self.db, sign_in.email)
        user = user or self._user_by_subject(sign_in.subject)
        others = self._other_users_with_email(sign_in.email, excluding=user)
        if user:
            return self._sync(user, sign_in, others)
        if others:
            return self._link(others, sign_in)
        return self._create(sign_in)

    def _user_by_subject(self, subject: str) -> Optional[UserModel]:
        return self.db.scalar(select(UserModel).where(UserModel.external_id == subject))

    def _other_users_with_email(
        self, email: str, excluding: Optional[UserModel]
    ) -> Sequence[UserModel]:
        query = select(UserModel).where(
            func.lower(UserModel.email) == func.lower(email)
        )
        if excluding:
            query = query.where(UserModel.id != excluding.id)
        return self.db.scalars(query.limit(2)).all()

    def _sync(
        self, user: UserModel, sign_in: _SignIn, others: Sequence[UserModel]
    ) -> UserModel:
        if not self._same_email(user.email, sign_in.email):
            if others:
                logger.warning(
                    f"Kept the email of user {user.id}: "
                    "the new one belongs to another user"
                )
            elif sign_in.may_use_email:
                user.email = sign_in.email
            else:
                logger.debug(
                    f"Kept the email of user {user.id}: the new one is not verified"
                )
        return self._copy_names(user, sign_in.identity)

    def _link(self, owners: Sequence[UserModel], sign_in: _SignIn) -> UserModel:
        if len(owners) > 1:
            logger.warning("Identity email matches several users")
            raise SignInRefusedError(
                "Several portal accounts use this email. Ask a portal admin for help"
            )
        if not sign_in.may_link:
            if sign_in.source == IdentitySource.USERINFO:
                logger.warning("Identity email belongs to a user with another subject")
                detail = "Your identity provider has not verified this email"
            else:
                logger.warning(
                    "Identity email belongs to a user with another subject and the "
                    "access token doesn't mark it verified. Set "
                    "OIDC_TRUST_UNVERIFIED_EMAIL if your identity provider never does"
                )
                detail = "Your access token doesn't mark this email as verified"
            raise SignInRefusedError(
                f"{detail}, so it can't be linked to the portal account "
                "that uses it. Ask a portal admin for help"
            )
        owner = owners[0]
        owner.external_id = sign_in.subject
        return self._copy_names(owner, sign_in.identity)

    def _create(self, sign_in: _SignIn) -> UserModel:
        if not sign_in.may_use_email:
            logger.warning("Refused a first sign-in with an unverified email")
            raise SignInRefusedError(
                "Verify your email at your identity provider "
                "before signing in to the portal"
            )
        created_user = UserCreate(
            email=sign_in.email,
            external_id=sign_in.subject,
            first_name=sign_in.identity.given_name,
            last_name=sign_in.identity.family_name,
        )
        user = UserModel(**created_user.model_dump())
        self.db.add(user)
        return user

    @staticmethod
    def _same_email(a: Optional[str], b: str) -> bool:
        return (a or "").lower() == b.lower()

    @staticmethod
    def _copy_names(user: UserModel, identity: OIDCIdentity) -> UserModel:
        user.first_name = identity.given_name
        user.last_name = identity.family_name
        return user
