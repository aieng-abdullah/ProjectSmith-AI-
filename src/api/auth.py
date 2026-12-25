"""JWT auth dependencies — Supabase access tokens (HS256 secret, JWKS asymmetric fallback)."""

import logging

import jwt
from fastapi import Depends, HTTPException, Request
from jwt import PyJWKClient

from llms.config import settings

logger = logging.getLogger(__name__)

_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    """Lazily build the JWKS client for Supabase asymmetric tokens."""
    global _jwks_client
    if _jwks_client is None:
        jwks_url = (
            f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json"
        )
        _jwks_client = PyJWKClient(jwks_url)
    return _jwks_client


def get_claims(request: Request) -> dict:
    """Validate the Authorization Bearer token and return its claims."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = header[len("Bearer "):].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    issuer = f"{settings.SUPABASE_URL}/auth/v1" if settings.SUPABASE_URL else None

    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "")
        logger.info("Auth attempt alg=%s kid=%s issuer=%s", alg, header.get("kid"), issuer)
        if alg == "HS256" and settings.SUPABASE_JWT_SECRET:
            claims = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                issuer=issuer,
                options={"verify_aud": False},
            )
        else:
            signing_key = _get_jwks_client().get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=[signing_key.algorithm_name],
                issuer=issuer,
                options={"verify_aud": False},
            )
        logger.info("Auth ok sub=%s", claims.get("sub"))
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError as e:
        logger.warning("Invalid token: %s: %s", type(e).__name__, e)
        raise HTTPException(status_code=401, detail="Invalid token")
    except Exception:
        logger.exception("Token validation failed")
        raise HTTPException(status_code=401, detail="Invalid token")

    return claims


_claims_dep = Depends(get_claims)


def require_user(claims: dict = _claims_dep) -> str:
    """FastAPI dependency returning the authenticated user id (JWT sub)."""
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="Token missing sub claim")
    return sub
