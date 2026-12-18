import hashlib
import secrets


def generate_token() -> str:
    return "dpp_mu_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
