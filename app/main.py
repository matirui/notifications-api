from fastapi import FastAPI

from logs import setup_logging
from users.router import router as users
from notifications.router import router as notifications
from config.db import lifespan

setup_logging()
app = FastAPI(lifespan=lifespan)

app.include_router(users)
app.include_router(notifications)