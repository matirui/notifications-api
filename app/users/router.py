from datetime import timedelta, datetime, UTC
from http.client import HTTPException
from typing import Annotated

from fastapi import APIRouter, status, BackgroundTasks, HTTPException
from fastapi.params import Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.auth import CurrentUser, generate_reset_token, hash_reset_token, hash_password, verify_password
from config.db import get_db
from mail_utils import send_forgot_password_email
from users.models import PasswordResetToken
from users.schemas import ForgotPasswordRequest, ResetPasswordRequest, ChangePasswordRequest
from config.settings import settings
from users import service
from users.exceptions import InvalidToken
from users.schemas import UserCreate, UserPrivate, Token, UserUpdate

router = APIRouter(
    prefix="/api/v1/users",
    tags=["users"]
)


@router.post("", response_model=UserPrivate, status_code=status.HTTP_201_CREATED)
async def register_user(db: Annotated[AsyncSession, Depends(get_db)], user: UserCreate):
    return await service.create(db, user)


@router.patch("", response_model=UserPrivate, status_code=status.HTTP_200_OK)
async def update_user(current_user: CurrentUser, user_update: UserUpdate, db: Annotated[AsyncSession, Depends(get_db)]):
    return await service.update_user(db, current_user, user_update)


@router.post("/token", response_model=Token)
async def login_token(
        db: Annotated[AsyncSession, Depends(get_db)],
        form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    return await service.login_token(db, form.username, form.password)


@router.get("/me", response_model=UserPrivate)
async def me(current_user: CurrentUser):
    return current_user


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
        db: Annotated[AsyncSession, Depends(get_db)],
        req: ForgotPasswordRequest,
        tasks: BackgroundTasks
):
    user = await service.get_by_email(db, req.email)
    if user:
        await service.delete_user_reset_tokens(db, user)

        token = generate_reset_token()
        reset_token = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(token),
            expires_at=datetime.now(UTC) + timedelta(minutes=settings.reset_token_expire_minutes),
        )
        db.add(reset_token)
        await db.commit()
        tasks.add_task(send_forgot_password_email, user.email, user.username, token)

    return {
        "message": "If an account exists with this email, you would receive password reset instructions"
    }


@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(
        db: Annotated[AsyncSession, Depends(get_db)],
        req: ResetPasswordRequest,
):
    token_hash = hash_reset_token(req.token)
    result = await db.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    reset_token = result.scalar_one_or_none()
    if not reset_token:
        raise InvalidToken()

    # TODO: .replace(tzinfo=UTC) is a quirk of SQLite, remove when switching to Postgres.
    if reset_token.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        await db.delete(reset_token)
        await db.commit()
        raise InvalidToken()

    user = await service.get_by_id(db, reset_token.user_id)
    # This should never happen
    if not user:
        raise InvalidToken()

    user.password_hash = hash_password(req.new_password)
    await service.delete_user_reset_tokens(db, user)
    await db.commit()
    return {
        "message": "Password reset successfully. Now you can log in with your new password."
    }


@router.patch("/me/change-password")
async def change_password(
        db: Annotated[AsyncSession, Depends(get_db)],
        current_user: CurrentUser,
        req: ChangePasswordRequest,
):
    if not verify_password(req.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    current_user.password_hash = hash_password(req.new_password)
    await service.delete_user_reset_tokens(db, current_user)
    await db.commit()
    return {
        "message": "Password changed successfully"
    }
