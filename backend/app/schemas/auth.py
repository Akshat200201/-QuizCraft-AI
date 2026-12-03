import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints

from app.schemas.common import APIModel

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def _password_strength(value: str) -> str:
    if value.strip() != value:
        raise ValueError("Password must not start or end with spaces.")
    if value.isdigit() or value.isalpha():
        raise ValueError("Password must include at least one letter and one number or symbol.")
    return value


Password = Annotated[
    str,
    Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH),
    AfterValidator(_password_strength),
]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: Password
    display_name: DisplayName | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    # No strength rules on login: just bound the size.
    password: Annotated[str, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]


class UserOut(APIModel):
    id: uuid.UUID
    email: str
    display_name: str
    created_at: datetime
