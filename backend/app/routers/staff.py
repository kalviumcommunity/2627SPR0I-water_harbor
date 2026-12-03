from datetime import datetime, timezone
from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import enforce_login_rate_limit
from app.core.security import (
    authenticate_staff,
    clear_staff_session_cookies,
    create_staff_session_token,
    decode_staff_session_token,
    get_current_staff_session,
    hash_access_key,
    is_access_key_in_use,
    require_admin_staff,
    require_admin_staff_read,
    require_staff_session,
    require_staff_session_with_csrf,
    revoke_staff_session,
    set_staff_session_cookies,
)
from app.db.session import get_db
from app.models.report import IssueReport, ReportStatus
from app.models.staff_account import StaffAccount
from app.schemas.report import StaffIssueReportResponse
from app.schemas.staff import (
    StaffAccountAdminView,
    StaffAccountCreate,
    StaffAccountPublic,
    StaffLoginRequest,
    StaffLogoutResponse,
    StaffSessionResponse,
)
from app.services.report_service import report_service

router = APIRouter(prefix="/staff", tags=["Staff Authentication & Operations"])


@router.post(
    "/login",
    response_model=StaffSessionResponse,
    dependencies=[Depends(enforce_login_rate_limit)],
)
def staff_login(
    login_in: StaffLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Authenticate a staff member using their identifier + access key (direct indexed lookup)
    or access key only, and issue an expiring signed HttpOnly session cookie plus CSRF token.
    """
    staff = authenticate_staff(db, access_key=login_in.access_key, identifier=login_in.identifier)
    if not staff:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid staff access key.",
        )

    session_token, csrf_token, expires_at = create_staff_session_token(staff)
    set_staff_session_cookies(
        response=response,
        request=request,
        session_token=session_token,
        csrf_token=csrf_token,
        max_age_seconds=settings.STAFF_SESSION_EXPIRE_MINUTES * 60,
    )

    return StaffSessionResponse(
        authenticated=True,
        staff=StaffAccountPublic.model_validate(staff),
        csrf_token=csrf_token,
        expires_at=expires_at,
    )


@router.get("/session", response_model=StaffSessionResponse)
def staff_session(
    session_data: Tuple[StaffAccount, dict] = Depends(get_current_staff_session),
):
    """Return the currently authenticated staff session details."""
    staff, payload = session_data
    return StaffSessionResponse(
        authenticated=True,
        staff=StaffAccountPublic.model_validate(staff),
        csrf_token=payload["csrf"],
        expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
    )


@router.post("/logout", response_model=StaffLogoutResponse)
def staff_logout(
    request: Request,
    response: Response,
    staff: StaffAccount = Depends(require_staff_session_with_csrf),
    db: Session = Depends(get_db),
):
    """Terminate the current staff session, register revocation in DB, and clear auth/CSRF cookies."""
    token = request.cookies.get(settings.STAFF_SESSION_COOKIE_NAME)
    if token:
        try:
            payload = decode_staff_session_token(token)
            expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
            revoke_staff_session(token=token, staff_id=staff.id, expires_at=expires_at, db=db)
        except Exception:
            pass

    clear_staff_session_cookies(response=response, request=request)
    return StaffLogoutResponse(message="Signed out successfully.")


@router.get("/reports", response_model=List[StaffIssueReportResponse])
def list_staff_reports(
    status_filter: Optional[str] = Query(
        None,
        alias="status",
        description="Filter reports by status (e.g. reported_unavailable, staff_confirmed_resolved)",
    ),
    water_point_id: Optional[int] = Query(
        None,
        description="Filter reports by water point ID",
    ),
    assigned: Optional[str] = Query(
        None,
        description="Filter reports by assignment ('me', 'unassigned', or numeric staff ID)",
    ),
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Limit for pagination"),
    staff: StaffAccount = Depends(require_staff_session),
    db: Session = Depends(get_db),
):
    """Retrieve full issue reports including staff-only fields for authenticated staff."""
    assigned_staff_id: Optional[int] = None
    unassigned_only: bool = False
    if assigned:
        norm = assigned.strip().lower()
        if norm == "me":
            assigned_staff_id = staff.id
        elif norm == "unassigned":
            unassigned_only = True
        elif norm in ("all", "*"):
            pass
        else:
            try:
                assigned_staff_id = int(norm)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid assigned filter value. Allowed: 'me', 'unassigned', or numeric staff ID.",
                )

    return report_service.list_reports(
        db,
        status_filter=status_filter,
        water_point_id=water_point_id,
        assigned_staff_id=assigned_staff_id,
        unassigned_only=unassigned_only,
        skip=skip,
        limit=limit,
    )


@router.get("/accounts", response_model=List[StaffAccountAdminView])
def list_staff_accounts(
    _admin: StaffAccount = Depends(require_admin_staff_read),
    db: Session = Depends(get_db),
):
    """List all staff accounts with role and status details (Admin-only, BL-5.6)."""
    return db.query(StaffAccount).order_by(StaffAccount.id.asc()).all()


@router.post("/accounts", response_model=StaffAccountAdminView, status_code=status.HTTP_201_CREATED)
def create_staff_account(
    account_in: StaffAccountCreate,
    _admin: StaffAccount = Depends(require_admin_staff),
    db: Session = Depends(get_db),
):
    """Provision a new staff account (Admin-only, BL-5.6)."""
    existing = (
        db.query(StaffAccount)
        .filter(func.lower(StaffAccount.identifier) == account_in.identifier.lower())
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Staff account with identifier '{account_in.identifier}' already exists.",
        )

    if is_access_key_in_use(db, account_in.access_key):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Access key is already in use by another staff account.",
        )

    new_account = StaffAccount(
        identifier=account_in.identifier,
        display_name=account_in.display_name,
        access_key_hash=hash_access_key(account_in.access_key),
        role=account_in.role,
        is_active=True,
    )
    db.add(new_account)
    db.commit()
    db.refresh(new_account)
    return new_account


@router.patch("/accounts/{id}/toggle-active", response_model=StaffAccountAdminView)
def toggle_staff_account_active(
    id: int,
    admin: StaffAccount = Depends(require_admin_staff),
    db: Session = Depends(get_db),
):
    """Toggle staff account active status (Admin-only, BL-5.6)."""
    if admin.id == id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own active administrative account.",
        )

    target = db.query(StaffAccount).filter(StaffAccount.id == id).first()
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff account not found.",
        )

    if target.is_active:
        open_count = (
            db.query(IssueReport)
            .filter(
                IssueReport.assigned_staff_id == target.id,
                IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
            )
            .count()
        )
        if open_count > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot deactivate '{target.display_name}': {open_count} unresolved issue(s) "
                    f"are still assigned to this account. Unclaim or reassign them first."
                ),
            )

    target.is_active = not target.is_active
    if not target.is_active:
        target.session_version += 1  # Invalidate any open sessions
    db.commit()
    db.refresh(target)
    return target

