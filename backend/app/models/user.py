"""User models."""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


class UserBase(BaseModel):
    """Base user model."""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)


class UserCreate(UserBase):
    """User creation model."""
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    """User login model."""
    email: EmailStr
    password: str


class UserInDB(UserBase):
    """User stored in database."""
    id: str
    hashed_password: str
    medications: List[str] = []  # List of medication IDs
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UserResponse(UserBase):
    """User response model."""
    id: str
    medications: List[str] = []
    created_at: datetime


class Token(BaseModel):
    """JWT token model."""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token payload data."""
    user_id: Optional[str] = None
