from collections.abc import Sequence
from typing import Annotated, Optional

import httpx
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth.api_key import secured_api_key
from app.core.auth.jwt import JWTToken, JWTTokenValid
from app.core.auth.oidc import OIDCIdentity, normalized_address
from app.core.logging import logger
from app.database.database import SystemDbSession
from app.settings import settings
from app.users.model import User as UserModel
from app.users.schema import User
from app.users.schema_request import UserCreate

SYSTEM_ACCOUNT_BOT_EXTERNAL_ID = "systemaccount_bot"


def update_db_user(
    oidc_user: OIDCIdentity,
    token: JWTToken,
    db: Session,
    email_verified: bool = True,
    require_verified: bool = False,
) -> User:
    try:
        with db.begin_nested():
            db_user = _upsert_user(
                oidc_user, token, db, email_verified, require_verified
            )
    except IntegrityError:
        with db.begin_nested():
            db_user = _upsert_user(
                oidc_user, token, db, email_verified, require_verified
            )
    db.commit()

    User.model_validate(db_user)
    return db_user


def _upsert_user(
    oidc_user: OIDCIdentity,
    token: JWTToken,
    db: Session,
    email_verified: bool,
    require_verified: bool,
) -> UserModel:
    by_subject = select(UserModel).where(UserModel.external_id == token.sub)
    db_user = db.scalar(by_subject)
    if _email_changed(db_user, oidc_user):
        _lock_email_ignoring_case(db, oidc_user.email)
        db_user = db_user or db.scalar(by_subject)
    email_changed = _email_changed(db_user, oidc_user)
    email_owners: Sequence[UserModel] = []
    if email_changed:
        email_owners = db.scalars(
            select(UserModel)
            .where(func.lower(UserModel.email) == oidc_user.email.lower())
            .limit(2)
        ).all()
    email_owner = email_owners[0] if email_owners else None
    if db_user:
        if email_owner:
            logger.warning(
                f"Kept the email of user {db_user.id}: the new one belongs to another user"
            )
        elif email_changed and (email_verified or not require_verified):
            db_user.email = oidc_user.email
        elif email_changed:
            logger.debug(
                f"Kept the email of user {db_user.id}: the new one is not verified"
            )
        db_user.first_name = oidc_user.given_name
        db_user.last_name = oidc_user.family_name
    elif email_owner:
        if len(email_owners) > 1:
            logger.warning("Identity email matches several users")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Several portal accounts use this email. "
                "Ask a portal admin for help",
            )
        if not email_verified:
            if require_verified:
                logger.warning("Identity email belongs to a user with another subject")
                detail = "Your identity provider has not verified this email"
            else:
                logger.warning(
                    "Identity email belongs to a user with another subject and the "
                    "access token doesn't mark it verified. Set "
                    "OIDC_TRUST_UNVERIFIED_EMAIL if your identity provider never does"
                )
                detail = "Your access token doesn't mark this email as verified"
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"{detail}, so it can't be linked to the portal account "
                "that uses it. Ask a portal admin for help",
            )
        db_user = email_owner
        db_user.external_id = token.sub
        db_user.first_name = oidc_user.given_name
        db_user.last_name = oidc_user.family_name
    else:
        if require_verified and not email_verified:
            logger.warning("Refused a first sign-in with an unverified email")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Verify your email at your identity provider "
                "before signing in to the portal",
            )
        created_user = UserCreate(
            email=oidc_user.email,
            external_id=token.sub,
            first_name=oidc_user.given_name,
            last_name=oidc_user.family_name,
        )
        db_user = UserModel(**created_user.model_dump())
        db.add(db_user)
    return db_user


def _email_changed(db_user: Optional[UserModel], oidc_user: OIDCIdentity) -> bool:
    return not db_user or (db_user.email or "").lower() != oidc_user.email.lower()


def _lock_email_ignoring_case(db: Session, email: str) -> None:
    db.execute(
        select(
            func.pg_advisory_xact_lock(
                func.hashtext("user_email"), func.hashtext(email.lower())
            )
        )
    )


if settings.OIDC_ENABLED:
    from app.core.auth.jwt import oidc

    def unvalidated_token(
        token: Annotated[str, Depends(oidc.oidc_dependency)] = "",
    ) -> str:
        return token

    def secured_call(
        token: Annotated[str, Depends(oidc.oidc_dependency)],
    ) -> JWTToken:
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing access token",
            )
        jwt = JWTTokenValid(token)
        if not jwt.is_valid():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired access token",
            )
        sub = jwt.valid_jwt_token.get(settings.OIDC_USER_ID_CLAIM)
        if not sub or not isinstance(sub, str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Access token lacks the user id claim",
            )
        return JWTToken(sub=sub, token=token, claims=jwt.valid_jwt_token)

    def authorize_user(
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
    ) -> User:
        if settings.OIDC_IDENTITY_SOURCE == "access_token":
            oidc_user = _identity_from_claims(token)
            return update_db_user(
                oidc_user,
                token,
                db,
                email_verified=_email_verified(token.claims, oidc_user.email),
            )
        oidc_user, body = _identity_from_userinfo(token)
        return update_db_user(
            oidc_user,
            token,
            db,
            email_verified=_email_verified(body, oidc_user.email),
            require_verified=True,
        )

    def _identity_from_userinfo(token: JWTToken) -> tuple[OIDCIdentity, dict]:
        try:
            response = httpx.post(
                url=oidc.userinfo_endpoint, headers={"Authorization": token.token}
            )
        except httpx.HTTPError as e:
            logger.warning(f"Userinfo unreachable: {type(e).__name__}")
            raise _identity_provider_unavailable()
        if response.status_code in (400, 401, 403):
            logger.warning(
                f"Userinfo rejected the access token: {response.status_code}"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Userinfo rejected the access token",
            )
        if not response.is_success:
            logger.warning(f"Userinfo failed with status {response.status_code}")
            raise _identity_provider_unavailable()
        try:
            body = response.json()
        except ValueError:
            logger.warning(
                "Userinfo answered with a body that is not JSON: "
                f"{response.headers.get('content-type')}"
            )
            raise _identity_provider_unavailable()
        try:
            return OIDCIdentity.model_validate(body), body
        except ValueError as e:
            logger.warning(f"Userinfo returned no usable identity: {type(e).__name__}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Userinfo returned no usable identity",
            )

    def _identity_from_claims(token: JWTToken) -> OIDCIdentity:
        try:
            return OIDCIdentity.from_claims(
                token.claims, token.sub, settings.OIDC_EMAIL_CLAIM
            )
        except ValueError as e:
            logger.warning(f"Access token lacks identity claims: {type(e).__name__}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Access token lacks identity claims",
            )

    def _email_verified(claims: dict, email: str) -> bool:
        if settings.OIDC_TRUST_UNVERIFIED_EMAIL:
            return True
        verified = claims.get("email_verified")
        if verified is not True and verified != "true":
            return False
        verified_email = normalized_address(claims.get("email"))
        return verified_email is not None and verified_email.lower() == email.lower()

    def _identity_provider_unavailable() -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider unavailable",
        )

    def api_key_authenticated(
        api_key: Annotated[bool, Depends(secured_api_key)],
        jwt_token: Annotated[str, Depends(unvalidated_token)],
    ) -> JWTToken:
        if not api_key and not jwt_token:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Unauthenticated"
            )
        if not api_key:
            return secured_call(jwt_token)
        else:
            return JWTToken(sub=SYSTEM_ACCOUNT_BOT_EXTERNAL_ID, token="")

    def get_authenticated_user(
        token: Annotated[JWTToken, Depends(api_key_authenticated)],
        db: SystemDbSession,
    ) -> User:
        result = db.scalars(
            select(UserModel).where(UserModel.external_id == token.sub)
        ).one_or_none()
        if not result:
            return authorize_user(token, db)
        return result

else:

    def unvalidated_token(token: str = "") -> str:
        return token

    def user(
        user: Annotated[
            Optional[str], Header(alias="X-User", include_in_schema=False)
        ] = None,
    ) -> str:
        if user:
            return user
        return settings.DEFAULT_USERNAME

    # The token dependency is replaced by the user we want to use in this mode
    def secured_call(
        token: Annotated[str, Depends(user)],
    ) -> JWTToken:
        return generate_default_jwt_token(user=token)

    def generate_default_jwt_token(
        user: str,
    ) -> JWTToken:
        return JWTToken(sub=user, token="")

    def authorize_user(
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
    ) -> User:
        if "@" not in token.sub:
            raise Exception("Default username must be an email address")
        name, _, family_name = token.sub.split("@")[0].partition(".")
        oidc_user = OIDCIdentity(
            sub=token.sub,
            name=name,
            family_name=family_name,
            email=token.sub,
            username=token.sub,
        )
        return update_db_user(oidc_user, token, db)

    def get_authenticated_user(
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
    ) -> User:
        user: Optional[User] = db.scalars(
            select(UserModel).where(UserModel.external_id == token.sub)
        ).one_or_none()
        if not user:
            return authorize_user(token, db)
        return user

    def api_key_authenticated(
        api_key: Annotated[bool, Depends(secured_api_key)],
        jwt_token: Annotated[str, Depends(unvalidated_token)],
    ) -> JWTToken:
        return secured_call(jwt_token)


AuthenticatedUser = Annotated[User, Depends(get_authenticated_user)]
