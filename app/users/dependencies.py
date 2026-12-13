from typing import Annotated

from fastapi.params import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from users import service
from config.db import get_db
from users.exceptions import UserNotFound


async def valid_user_id(db: Annotated[AsyncSession, Depends(get_db)], user_id: int):
    user = await service.get_by_id(db, user_id)
    if not user:
        raise UserNotFound()
    return user



