"""
Auth API routes — sign-up, sign-in, and current-user lookup.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.schemas import SignUpRequest, SignInRequest, AuthResponse, UserOut
from app.auth.utils import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user
from app.db.database import get_db

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/signup", response_model=AuthResponse)
async def sign_up(body: SignUpRequest, cur=Depends(get_db)):
    """Register a new user. Returns a JWT on success."""

    # 1. Check if email already exists
    await cur.execute("SELECT id FROM users WHERE email = %s", (body.email,))
    if await cur.fetchone():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    # 2. Hash password & insert
    hashed = hash_password(body.password)
    await cur.execute(
        "INSERT INTO users (full_name, email, hashed_password) VALUES (%s, %s, %s)",
        (body.full_name, body.email, hashed),
    )
    user_id = cur.lastrowid

    # 3. Generate token
    token = create_access_token({"user_id": user_id})

    return AuthResponse(
        access_token=token,
        user=UserOut(id=user_id, full_name=body.full_name, email=body.email),
    )


@auth_router.post("/signin", response_model=AuthResponse)
async def sign_in(body: SignInRequest, cur=Depends(get_db)):
    """Authenticate with email + password. Returns a JWT on success."""

    await cur.execute(
        "SELECT id, full_name, email, hashed_password FROM users WHERE email = %s",
        (body.email,),
    )
    user = await cur.fetchone()

    if not user or not verify_password(body.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token({"user_id": user["id"]})

    return AuthResponse(
        access_token=token,
        user=UserOut(id=user["id"], full_name=user["full_name"], email=user["email"]),
    )


@auth_router.get("/me", response_model=UserOut)
async def get_me(user=Depends(get_current_user)):
    """Return the currently authenticated user."""
    return UserOut(id=user["id"], full_name=user["full_name"], email=user["email"])
