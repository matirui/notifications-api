from typing import Annotated

from fastapi import APIRouter, status
from fastapi.params import Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from auth import CurrentUser
from db import get_db
from users import service
from users.schemas import UserCreate, UserPrivate, Token, UserUpdate

router = APIRouter(
    prefix="/api/v1/users",
    tags=["users"]
)

@router.post("", response_model=UserPrivate, status_code=status.HTTP_201_CREATED)
async def register_user(db: Annotated[AsyncSession, Depends(get_db)], user: UserCreate):
    await service.create(db, user)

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
