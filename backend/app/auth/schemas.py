"""
Pydantic schemas for authentication endpoints.
"""

from pydantic import BaseModel, EmailStr


class SignUpRequest(BaseModel):
    """Body for POST /auth/signup."""
    full_name: str
    email: str
    password: str


class SignInRequest(BaseModel):
    """Body for POST /auth/signin."""
    email: str
    password: str


class UserOut(BaseModel):
    """Safe user representation (no password)."""
    id: int
    full_name: str
    email: str


class AuthResponse(BaseModel):
    """Returned on successful sign-in / sign-up."""
    access_token: str
    token_type: str = "bearer"
    user: UserOut
