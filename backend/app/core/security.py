"""
Security, Argon2id key verification, and HttpOnly signed session utilities.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.revoked_session import RevokedSession
from app.models.staff_account import StaffAccount

_password_hasher = PasswordHasher(type=Type.ID)
_DUMMY_KEY_HASH = _password_hasher.hash("dummy-timing-guard-key")


def hash_access_key(plain_key: str) -> str:
    """Hash a plaintext staff access key using Argon2id."""
    if not plain_key or not plain_key.strip():
        raise ValueError("Access key must be a non-empty string.")
    return _password_hasher.hash(plain_key)


def verify_access_key(plain_key: str, key_hash: str) -> bool:
    """Verify a plaintext access key against an Argon2id hash."""
    if not plain_key or not key_hash:
        return False
    try:
        return _password_hasher.verify(key_hash, plain_key)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def is_access_key_in_use(
    db: Session,
    plain_key: str,
    exclude_id: Optional[int] = None,
) -> bool:
    """Return True if any existing staff account already uses the given access key."""
    query = db.query(StaffAccount)
    if exclude_id is not None:
        query = query.filter(StaffAccount.id != exclude_id)
    for existing in query.all():
        if verify_access_key(plain_key, existing.access_key_hash):
            return True
    return False


def authenticate_staff(
    db: Session,
    access_key: str,
    identifier: Optional[str] = None,
) -> Optional[StaffAccount]:
    """
    BL-2.7: Identify and authenticate an active StaffAccount from submitted credentials.
    When identifier is provided, performs a direct indexed lookup and executes exactly ONE
    Argon2id password verification, eliminating O(N) credential scans.
    """
    if not access_key or not access_key.strip():
        verify_access_key("invalid-key", _DUMMY_KEY_HASH)
        return None

    if identifier and identifier.strip():
        ident = identifier.strip().lower()
        account = (
            db.query(StaffAccount)
            .filter(StaffAccount.identifier == ident, StaffAccount.is_active.is_(True))
            .first()
        )
        if not account:
            # Constant-time dummy verification to guard against timing attacks
            verify_access_key(access_key, _DUMMY_KEY_HASH)
            return None

        if verify_access_key(access_key, account.access_key_hash):
            return account
        return None

    # Fallback to linear scan if identifier is not supplied
    return authenticate_staff_by_key(db, access_key)


def authenticate_staff_by_key(db: Session, access_key: str) -> Optional[StaffAccount]:
    """
    Identify and authenticate an active StaffAccount from a submitted access key.
    Returns the matching active StaffAccount, or None if invalid/inactive.
    """
    if not access_key or not access_key.strip():
        verify_access_key("invalid-key", _DUMMY_KEY_HASH)
        return None

    active_accounts = (
        db.query(StaffAccount)
        .filter(StaffAccount.is_active.is_(True))
        .order_by(StaffAccount.id.asc())
        .all()
    )

    matched_account: Optional[StaffAccount] = None
    for account in active_accounts:
        if verify_access_key(access_key, account.access_key_hash):
            matched_account = account

    if matched_account is None:
        if not active_accounts:
            verify_access_key(access_key, _DUMMY_KEY_HASH)
        return None

    return matched_account


def create_staff_session_token(
    staff: StaffAccount,
    expires_delta: Optional[timedelta] = None,
) -> Tuple[str, str, datetime]:
    """
    Create a signed JWT staff session token containing a session-bound CSRF token.
    Returns (encoded_token, csrf_token, expires_at).
    """
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.STAFF_SESSION_EXPIRE_MINUTES)
    expires_at = now + delta
    csrf_token = secrets.token_urlsafe(32)

    payload = {
        "sub": str(staff.id),
        "staff_identifier": staff.identifier,
        "display_name": staff.display_name,
        "sv": staff.session_version,
        "csrf": csrf_token,
        "type": "staff_session",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.session_secret, algorithm=settings.JWT_ALGORITHM)
    return token, csrf_token, expires_at


def decode_staff_session_token(token: str) -> dict:
    """Decode and validate a signed staff session JWT."""
    try:
        payload = jwt.decode(
            token,
            settings.session_secret,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["exp", "sub", "csrf", "type"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff session has expired. Please sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid staff session.",
        )

    if payload.get("type") != "staff_session":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid staff session token type.",
        )
    return payload


def is_secure_cookie_request(request: Request) -> bool:
    """Determine whether cookies should carry the Secure attribute."""
    if settings.ENVIRONMENT == "production":
        return True
    if settings.SESSION_COOKIE_SECURE is not None:
        return settings.SESSION_COOKIE_SECURE
    return request.url.scheme == "https"


def set_staff_session_cookies(
    response: Response,
    request: Request,
    session_token: str,
    csrf_token: str,
    max_age_seconds: int,
) -> None:
    """Attach HttpOnly session cookie and readable CSRF token cookie."""
    secure = is_secure_cookie_request(request)
    response.set_cookie(
        key=settings.STAFF_SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        secure=secure,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        max_age=max_age_seconds,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        max_age=max_age_seconds,
        path="/",
    )


def clear_staff_session_cookies(response: Response, request: Request) -> None:
    """Remove staff session and CSRF cookies."""
    secure = is_secure_cookie_request(request)
    response.delete_cookie(
        key=settings.STAFF_SESSION_COOKIE_NAME,
        path="/",
        secure=secure,
        samesite=settings.SESSION_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        path="/",
        secure=secure,
        samesite=settings.SESSION_COOKIE_SAMESITE,
    )


def revoke_staff_session(
    token: str,
    staff_id: int,
    expires_at: datetime,
    db: Session,
) -> None:
    """
    BL-2.5: Register session token hash in revoked_sessions blacklist table.
    """
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    revoked = RevokedSession(
        token_hash=token_hash,
        staff_id=staff_id,
        expires_at=expires_at,
        revoked_at=datetime.now(timezone.utc),
    )
    db.merge(revoked)
    db.commit()


def get_current_staff_session(
    request: Request,
    db: Session = Depends(get_db),
) -> Tuple[StaffAccount, dict]:
    """Validate the HttpOnly staff session cookie and return (StaffAccount, claims)."""
    token = request.cookies.get(settings.STAFF_SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff authentication required.",
        )

    # BL-2.5: Verify cryptographic revocation status
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    is_revoked = db.query(RevokedSession.token_hash).filter(RevokedSession.token_hash == token_hash).first()
    if is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff session has been revoked. Please sign in again.",
        )

    payload = decode_staff_session_token(token)
    try:
        staff_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid staff session subject.",
        )

    staff = (
        db.query(StaffAccount)
        .filter(StaffAccount.id == staff_id, StaffAccount.is_active.is_(True))
        .first()
    )
    if not staff:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff session is no longer active.",
        )

    if payload.get("sv") != staff.session_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff session has been invalidated. Please sign in again.",
        )

    return staff, payload


def require_staff_session(
    session_data: Tuple[StaffAccount, dict] = Depends(get_current_staff_session),
) -> StaffAccount:
    """Require a valid authenticated staff session for read operations."""
    staff, _ = session_data
    return staff


def get_optional_staff_session(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[StaffAccount]:
    """
    Return the authenticated StaffAccount if a valid session cookie is present,
    or None for anonymous/invalid requests. Never raises on missing/expired cookies.
    """
    token = request.cookies.get(settings.STAFF_SESSION_COOKIE_NAME)
    if not token:
        return None
    try:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if db.query(RevokedSession.token_hash).filter(RevokedSession.token_hash == token_hash).first():
            return None
        payload = decode_staff_session_token(token)
        staff_id = int(payload["sub"])
    except (HTTPException, KeyError, TypeError, ValueError):
        return None

    staff = (
        db.query(StaffAccount)
        .filter(StaffAccount.id == staff_id, StaffAccount.is_active.is_(True))
        .first()
    )
    if not staff or payload.get("sv") != staff.session_version:
        return None
    return staff


def require_staff_session_with_csrf(
    request: Request,
    session_data: Tuple[StaffAccount, dict] = Depends(get_current_staff_session),
) -> StaffAccount:
    """
    Require both a valid authenticated staff session cookie and a matching
    X-CSRF-Token header bound to the session token.
    """
    staff, payload = session_data
    csrf_header = request.headers.get("X-CSRF-Token")
    expected_csrf = payload.get("csrf")

    if not csrf_header or not expected_csrf or not hmac.compare_digest(csrf_header, expected_csrf):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF verification failed: missing or invalid X-CSRF-Token header.",
        )

    return staff


def require_admin_staff_read(
    staff: StaffAccount = Depends(require_staff_session),
) -> StaffAccount:
    """
    Restrict admin-only read endpoints (e.g. GET /api/staff/accounts) to admins
    without requiring a CSRF header on safe GET requests.
    """
    if staff.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative role required to view this resource.",
        )
    return staff


def require_admin_staff(
    staff: StaffAccount = Depends(require_staff_session_with_csrf),
) -> StaffAccount:
    """
    BL-2.6b: Restrict campus infrastructure mutations (water points, locations) to admins.
    Technicians cannot perform infrastructure mutations and receive 403 Forbidden.
    """
    if staff.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative role required for campus infrastructure mutations.",
        )
    return staff


def verify_anonymous_mutation_origin(request: Request) -> None:
    """
    CSRF protection for anonymous cookie-authenticated mutations
    (e.g. POST /api/reports/{id}/confirm).

    - Rejects cross-site requests without a trusted Origin.
    - When Origin is present, requires an exact match against settings.CORS_ORIGINS
      (rejects 'null' and untrusted origins).
    - When Origin is absent, allows only explicit same-origin Fetch Metadata
      (Sec-Fetch-Site: same-origin) so browser cross-site requests cannot bypass
      validation by omitting Origin.
    """
    allowed_origins = {o.rstrip("/") for o in settings.CORS_ORIGINS if o and o != "*"}
    origin = request.headers.get("origin")
    sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()

    if origin is not None:
        normalized_origin = origin.strip().rstrip("/")
        if not normalized_origin or normalized_origin.lower() == "null":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Origin verification failed: null or empty origin is not permitted.",
            )
        if normalized_origin not in allowed_origins:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Origin verification failed: untrusted request origin.",
            )
        return

    # Origin header absent: only permit explicit same-origin browser metadata
    if sec_fetch_site == "same-origin":
        return

    if sec_fetch_site in ("cross-site", "same-site", "none"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-site request rejected: missing trusted Origin header.",
        )

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Origin verification failed: Origin header is required.",
    )
