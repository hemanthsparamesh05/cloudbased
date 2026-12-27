import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import create_access_token, decode_token, get_current_user, verify_login
from app.config import settings
from app.database import get_db
from app.models import User
from app.rate_limit import account_limiter, address_limiter, sign_in_limiter
from app.schemas import LoginRequest, MfaRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    address = _client_address(request)
    account = str(body.email).casefold()
    pair = f"password:{account}:{address}"
    sign_in_limiter.attempt(pair)
    address_limiter.attempt(address)
    account_limiter.attempt(account)

    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    active_hash = user.hashed_password if user and user.is_active else None
    if not verify_login(body.password, active_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    sign_in_limiter.clear(pair)
    address_limiter.undo(address)
    account_limiter.undo(account)

    pending = create_access_token(user.email, user.role, expires_minutes=10, stage="mfa")
    return TokenResponse(
        access_token=pending, mfa_required=True, mfa_demo_code=settings.mfa_demo_code
    )


@router.post("/mfa", response_model=TokenResponse)
async def verify_mfa(
    body: MfaRequest, request: Request, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    # The password step must have succeeded: require its short-lived MFA token.
    pending = decode_token(body.mfa_token, expected_stage="mfa")
    if pending["sub"].casefold() != str(body.email).casefold():
        raise HTTPException(status_code=401, detail="MFA session does not match this user")
    key = f"mfa:{pending['sub'].casefold()}:{_client_address(request)}"
    sign_in_limiter.attempt(key)
    if not secrets.compare_digest(body.code.encode(), settings.mfa_demo_code.encode()):
        raise HTTPException(status_code=401, detail="Wrong code")
    sign_in_limiter.clear(key)

    result = await db.execute(select(User).where(User.email == pending["sub"]))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found")
    token = create_access_token(user.email, user.role)
    return TokenResponse(access_token=token, mfa_required=False)


@router.get("/me", response_model=UserOut)
async def me(user: UserOut = Depends(get_current_user)) -> UserOut:
    return user
