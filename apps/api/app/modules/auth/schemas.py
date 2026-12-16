from typing import Annotated

from pydantic import EmailStr, Field, StringConstraints

from app.common.schemas import APIInput
from app.modules.users.schemas import Name, Timezone

# Passwords are taken verbatim: no trimming (unlike other input strings).
NewPassword = Annotated[
    str, StringConstraints(strip_whitespace=False, min_length=8, max_length=128)
]
AnyPassword = Annotated[
    str, StringConstraints(strip_whitespace=False, min_length=1, max_length=128)
]
OpaqueToken = Annotated[str, Field(min_length=10, max_length=200)]


class RegisterIn(APIInput):
    name: Name
    email: EmailStr
    password: NewPassword
    # Detected by the browser at sign-up; changeable later in settings.
    timezone: Timezone = "UTC"


class LoginIn(APIInput):
    email: EmailStr
    password: AnyPassword


class TokenIn(APIInput):
    token: OpaqueToken


class PasswordResetRequestIn(APIInput):
    email: EmailStr


class PasswordResetConfirmIn(APIInput):
    token: OpaqueToken
    new_password: NewPassword


class PasswordChangeIn(APIInput):
    current_password: AnyPassword
    new_password: NewPassword


class AccountDeleteIn(APIInput):
    """Deleting an account needs the password again, even with a valid session."""

    password: AnyPassword
