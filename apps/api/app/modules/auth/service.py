"""Authentication business logic: accounts, sessions and one-time tokens.

Sessions
--------
A login starts a *session*: a family of refresh tokens sharing `family_id`. The access
token (JWT) carries that id as `sid`, and every authenticated request checks the
session is still live, so logout and password reset take effect immediately.

Each refresh rotates the token. Presenting an already-rotated token is treated as
theft and revokes the whole family, except within a short grace window (two tabs
refreshing at once), where a sibling token is issued instead.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, select, update
from sqlalchemy.orm import Session

from app.common.time import utcnow
from app.core.config import get_settings
from app.core.email import EmailMessage, EmailSender
from app.core.exceptions import AppError, ConflictError, UnauthorizedError
from app.modules.auth.cookies import SessionTokens
from app.modules.auth.models import RefreshToken, TokenPurpose, UserToken
from app.modules.auth.passwords import (
    burn_verification_time,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.modules.auth.schemas import RegisterIn
from app.modules.auth.tokens import create_access_token, hash_token, new_opaque_token
from app.modules.users.models import User


class InvalidTokenError(AppError):
    status_code = 400
    code = "invalid_token"
    default_message = "This link is invalid or has expired."


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


# --- Accounts ----------------------------------------------------------------------------


def register(db: Session, data: RegisterIn, sender: EmailSender) -> tuple[User, SessionTokens]:
    email = normalize_email(data.email)
    if get_user_by_email(db, email) is not None:
        raise ConflictError("An account with this email already exists.", code="email_taken")
    user = User(
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
        timezone=data.timezone,
    )
    db.add(user)
    db.flush()
    tokens = _start_session(db, user)
    _send_verification_email(db, user, sender)
    db.commit()
    return user, tokens


def login(db: Session, email: str, password: str) -> tuple[User, SessionTokens]:
    user = get_user_by_email(db, email)
    if user is None:
        burn_verification_time(password)
        raise UnauthorizedError("Incorrect email or password.", code="invalid_credentials")
    if not verify_password(user.password_hash, password):
        raise UnauthorizedError("Incorrect email or password.", code="invalid_credentials")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    tokens = _start_session(db, user)
    db.commit()
    return user, tokens


# --- Sessions ----------------------------------------------------------------------------


def _start_session(db: Session, user: User) -> SessionTokens:
    tokens, _ = _issue_refresh_token(db, user.id, family_id=uuid.uuid4(), now=utcnow())
    return tokens


def _issue_refresh_token(
    db: Session, user_id: uuid.UUID, family_id: uuid.UUID, now: datetime
) -> tuple[SessionTokens, RefreshToken]:
    raw, token_hash = new_opaque_token()
    token = RefreshToken(
        user_id=user_id,
        family_id=family_id,
        token_hash=token_hash,
        expires_at=now + timedelta(days=get_settings().refresh_token_ttl_days),
    )
    db.add(token)
    db.flush()
    tokens = SessionTokens(
        access_token=create_access_token(user_id, family_id, now), refresh_token=raw
    )
    return tokens, token


def refresh_session(db: Session, raw_refresh_token: str) -> SessionTokens:
    """Rotate a refresh token and return fresh tokens for the same session."""
    now = utcnow()
    token = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw_refresh_token))
        .with_for_update()
    )
    if token is None or token.expires_at <= now:
        raise UnauthorizedError(
            "Your session has expired. Please sign in again.", code="session_expired"
        )

    if token.revoked_at is not None:
        rotated_recently = token.replaced_by_id is not None and (
            now - token.revoked_at
        ) <= timedelta(seconds=get_settings().refresh_reuse_grace_seconds)
        if rotated_recently and is_session_active(db, token.user_id, token.family_id, now):
            tokens, _ = _issue_refresh_token(db, token.user_id, token.family_id, now)
            db.commit()
            return tokens
        # A rotated token was replayed: assume it was stolen and end the session.
        _revoke_family(db, token.family_id, now)
        db.commit()
        raise UnauthorizedError(
            "Your session has ended. Please sign in again.", code="session_revoked"
        )

    tokens, replacement = _issue_refresh_token(db, token.user_id, token.family_id, now)
    token.revoked_at = now
    token.replaced_by_id = replacement.id
    db.commit()
    return tokens


def is_session_active(
    db: Session, user_id: uuid.UUID, family_id: uuid.UUID, now: datetime | None = None
) -> bool:
    now = now or utcnow()
    return bool(
        db.scalar(
            select(
                exists().where(
                    RefreshToken.user_id == user_id,
                    RefreshToken.family_id == family_id,
                    RefreshToken.revoked_at.is_(None),
                    RefreshToken.expires_at > now,
                )
            )
        )
    )


def logout(db: Session, raw_refresh_token: str | None, session_id: uuid.UUID | None) -> None:
    """End the current session, identified by the refresh cookie and/or access token."""
    now = utcnow()
    family_ids: set[uuid.UUID] = set()
    if session_id is not None:
        family_ids.add(session_id)
    if raw_refresh_token:
        family_id = db.scalar(
            select(RefreshToken.family_id).where(
                RefreshToken.token_hash == hash_token(raw_refresh_token)
            )
        )
        if family_id is not None:
            family_ids.add(family_id)
    for family_id in family_ids:
        _revoke_family(db, family_id, now)
    db.commit()


def logout_everywhere(db: Session, user: User) -> None:
    revoke_all_sessions(db, user.id, utcnow())
    db.commit()


def _revoke_family(db: Session, family_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


def revoke_all_sessions(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


# --- One-time tokens (email verification, password reset) --------------------------------


def _issue_user_token(
    db: Session, user: User, purpose: TokenPurpose, ttl: timedelta, now: datetime
) -> str:
    """Create a single-use token, invalidating any outstanding one for the same purpose."""
    db.execute(
        update(UserToken)
        .where(
            UserToken.user_id == user.id,
            UserToken.purpose == purpose,
            UserToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    raw, token_hash = new_opaque_token()
    db.add(UserToken(user_id=user.id, purpose=purpose, token_hash=token_hash, expires_at=now + ttl))
    db.flush()
    return raw


def _consume_user_token(db: Session, raw: str, purpose: TokenPurpose) -> User:
    now = utcnow()
    token = db.scalar(
        select(UserToken)
        .where(UserToken.token_hash == hash_token(raw), UserToken.purpose == purpose)
        .with_for_update()
    )
    if token is None or token.consumed_at is not None or token.expires_at <= now:
        raise InvalidTokenError()
    token.consumed_at = now
    return db.get_one(User, token.user_id)


def _send_verification_email(db: Session, user: User, sender: EmailSender) -> None:
    settings = get_settings()
    raw = _issue_user_token(
        db,
        user,
        TokenPurpose.EMAIL_VERIFICATION,
        timedelta(hours=settings.email_verification_ttl_hours),
        utcnow(),
    )
    link = f"{settings.web_app_url}/verify-email?token={raw}"
    sender.send(
        EmailMessage(
            to=user.email,
            subject="Confirm your email for Pulse",
            text=(
                f"Hi {user.name},\n\nConfirm your email address by opening this link:\n{link}\n\n"
                f"The link expires in {settings.email_verification_ttl_hours} hours."
            ),
        )
    )


def resend_verification_email(db: Session, user: User, sender: EmailSender) -> None:
    if user.email_verified_at is not None:
        return
    _send_verification_email(db, user, sender)
    db.commit()


def verify_email(db: Session, raw_token: str) -> User:
    user = _consume_user_token(db, raw_token, TokenPurpose.EMAIL_VERIFICATION)
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()
    db.commit()
    return user


def request_password_reset(db: Session, email: str, sender: EmailSender) -> None:
    """Send a reset link if the account exists. Callers must not reveal which it was."""
    user = get_user_by_email(db, email)
    if user is None:
        return
    settings = get_settings()
    raw = _issue_user_token(
        db,
        user,
        TokenPurpose.PASSWORD_RESET,
        timedelta(minutes=settings.password_reset_ttl_minutes),
        utcnow(),
    )
    link = f"{settings.web_app_url}/reset-password?token={raw}"
    sender.send(
        EmailMessage(
            to=user.email,
            subject="Reset your Pulse password",
            text=(
                f"Hi {user.name},\n\nSomeone asked to reset your Pulse password. If it was you, "
                f"open this link:\n{link}\n\nThe link expires in "
                f"{settings.password_reset_ttl_minutes} minutes. If it wasn't you, ignore this "
                "email; your password has not changed."
            ),
        )
    )
    db.commit()


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    user = _consume_user_token(db, raw_token, TokenPurpose.PASSWORD_RESET)
    now = utcnow()
    user.password_hash = hash_password(new_password)
    # Whoever had the account should be signed out everywhere.
    revoke_all_sessions(db, user.id, now)
    # Receiving the reset link proves control of the inbox.
    if user.email_verified_at is None:
        user.email_verified_at = now
    db.commit()


# --- Account settings ----------------------------------------------------------------


class InvalidPasswordError(AppError):
    status_code = 400
    code = "invalid_password"
    default_message = "Your current password is incorrect."


def _check_password(user: User, password: str, message: str | None = None) -> None:
    if not verify_password(user.password_hash, password):
        raise InvalidPasswordError(message)


def change_password(
    db: Session,
    user: User,
    session_id: uuid.UUID,
    current_password: str,
    new_password: str,
    sender: EmailSender,
) -> None:
    """Set a new password. This session stays signed in; every other session ends,
    and the owner gets an email in case it wasn't them."""
    _check_password(user, current_password)
    if verify_password(user.password_hash, new_password):
        raise AppError(
            "Choose a password different from your current one.", code="password_unchanged"
        )
    user.password_hash = hash_password(new_password)
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.family_id != session_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )
    db.commit()
    sender.send(
        EmailMessage(
            to=user.email,
            subject="Your Pulse password was changed",
            text=(
                f"Hi {user.name},\n\nThe password for your Pulse account was just changed, and "
                "your other devices were signed out. If this wasn't you, reset your password "
                f"now: {get_settings().web_app_url}/forgot-password"
            ),
        )
    )


def delete_account(db: Session, user: User, password: str) -> None:
    """Permanently delete the user and everything they own. Every table references
    users with ON DELETE CASCADE, so one statement removes routines, activities,
    history, tasks, subscriptions and sessions."""
    _check_password(user, password, "That password is incorrect.")
    db.execute(delete(User).where(User.id == user.id))
    db.commit()
