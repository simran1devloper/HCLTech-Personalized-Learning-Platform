"""
routes/auth.py — Authentication endpoints
POST /auth/register
POST /auth/login
POST /auth/forgot-password
POST /auth/reset-password
"""

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import update

from app.core import access, password_reset
from app.core.config import get_settings
from app.core.security import current_user_id, limit
from app.infrastructure.database import tables as T
from app.infrastructure.database.roles import RoleRepository
from app.infrastructure.database.session import get_database
from config import settings
from schemas.auth_schema import RegisterRequest, LoginRequest, TokenResponse, UserOut, MeOut, ForgotPasswordRequest, ResetPasswordRequest, MessageOut
from utils.supabase_client import get_supabase
from utils.security import hash_password, verify_password
from utils.jwt_handler import create_access_token

router = APIRouter()

EXISTS = "An account with this email already exists."


def _client(request: Request) -> str:
    """The caller's network address (the first X-Forwarded-For entry behind a hosting proxy)."""
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")


def _email_taken(db, email: str) -> bool:
    return bool(db.table("users").select("id").eq("email", email).execute().data)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user"
)
def register(payload: RegisterRequest, request: Request):
    """
    Create a new user account.

    - Validates email uniqueness
    - Hashes password with bcrypt
    - Returns JWT access token
    """
    limit("register", _client(request), 6 * get_settings().AUTH_RATE_LIMIT_PER_MINUTE)
    db = get_supabase()

    # Check if email already exists
    if _email_taken(db, payload.email.lower()):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EXISTS)

    # Hash password
    password_hash = hash_password(payload.password)

    # Insert user
    try:
        result = (
            db.table("users")
              .insert({
                  "name":          payload.name.strip(),
                  "email":         payload.email.lower(),
                  "password_hash": password_hash
              })
              .execute()
        )
    except Exception:
        if _email_taken(db, payload.email.lower()):   # a simultaneous sign-up with this address got there first
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EXISTS)
        raise

    if not result.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create account. Please try again."
        )

    user = result.data[0]

    # Issue token
    token = create_access_token(data={"sub": str(user["id"]), "ver": 0})

    return TokenResponse(
        access_token=token,
        user=UserOut(id=str(user["id"]), name=user["name"], email=user["email"])
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login with email and password"
)
def login(payload: LoginRequest, request: Request):
    """
    Authenticate a user.

    - Verifies email and password
    - Returns JWT access token
    """
    per_minute = get_settings().AUTH_RATE_LIMIT_PER_MINUTE
    limit("login-account", payload.email.lower(), per_minute)
    limit("login-address", _client(request), 6 * per_minute)
    db = get_supabase()

    # Fetch user by email
    result = (
        db.table("users")
          .select("*")
          .eq("email", payload.email.lower())
          .execute()
    )

    if not result.data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    user = result.data[0]

    # Verify password
    if not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    if user.get("status", "active") != "active":      # told only to someone who knows the password
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account has been disabled. Contact an administrator.")
    if settings.DB_BACKEND == "sqlite":
        database = get_database()
        with database.begin() as c:
            c.execute(update(T.users).where(T.users.c.id == str(user["id"])).values(last_seen_at=datetime.now(timezone.utc)))

    # Issue token
    token = create_access_token(data={"sub": str(user["id"]), "ver": int(user.get("token_version") or 0)})

    return TokenResponse(
        access_token=token,
        user=UserOut(id=str(user["id"]), name=user["name"], email=user["email"])
    )


SENT = "If an account exists for that email, we have sent a link to reset the password."
BAD_LINK = "This reset link is invalid or has expired. Request a new one."


def _send_reset(email: str) -> None:
    found = get_supabase().table("users").select("*").eq("email", email).execute().data
    if found and found[0].get("status", "active") == "active":      # a reset must not revive a disabled account
        user = found[0]
        password_reset.deliver(user["email"], password_reset.reset_link(password_reset.make_token(str(user["id"]), user["password_hash"])))


@router.post("/forgot-password", response_model=MessageOut, status_code=status.HTTP_202_ACCEPTED, summary="Email a password reset link")
def forgot_password(payload: ForgotPasswordRequest, request: Request, background: BackgroundTasks):
    """Same answer whether or not the address has an account. The lookup and email happen after the response, so timing gives nothing away."""
    limit("forgot-address", _client(request), 2 * get_settings().AUTH_RATE_LIMIT_PER_MINUTE)
    limit("forgot-account", payload.email.lower(), 3)
    background.add_task(_send_reset, payload.email.lower())
    return MessageOut(message=SENT)


@router.post("/reset-password", response_model=MessageOut, summary="Set a new password using an emailed link")
def reset_password(payload: ResetPasswordRequest, request: Request):
    """Changes the password and signs the account out everywhere."""
    limit("reset-address", _client(request), get_settings().AUTH_RATE_LIMIT_PER_MINUTE)
    bad = HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=BAD_LINK)
    user_id = password_reset.subject(payload.token)
    db = get_supabase()
    found = db.table("users").select("*").eq("id", user_id).execute().data if user_id else None
    if not found or found[0].get("status", "active") != "active" or not password_reset.is_valid(payload.token, user_id, found[0]["password_hash"]):
        raise bad
    new_hash = hash_password(payload.password)
    if settings.DB_BACKEND == "sqlite":
        with get_database().begin() as c:     # matching the old hash makes two simultaneous uses of one link impossible
            changed = c.execute(update(T.users).where(T.users.c.id == user_id, T.users.c.password_hash == found[0]["password_hash"])
                                .values(password_hash=new_hash, token_version=T.users.c.token_version + 1)).rowcount
        if not changed:
            raise bad
        access.invalidate(user_id)
    else:
        db.table("users").update({"password_hash": new_hash}).eq("id", user_id).execute()
    return MessageOut(message="Password updated. Sign in with your new password.")


@router.get("/me", response_model=MeOut, summary="The signed-in user and their access roles")
def me(user_id: str = Depends(current_user_id)):
    found = get_supabase().table("users").select("*").eq("id", user_id).execute().data
    if not found:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found.")
    user = found[0]
    return MeOut(id=str(user["id"]), name=user["name"], email=user["email"], status=user.get("status", "active"),
                 roles=sorted(RoleRepository(get_database()).roles_of(user_id)))
