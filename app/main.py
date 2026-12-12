from fastapi import FastAPI

from users.router import router as users
from notifications.router import router as notifications
from db import lifespan
app = FastAPI(lifespan=lifespan)

app.include_router(users)
app.include_router(notifications)