from fastapi import FastAPI

from config.db import lifespan
from config.logs import setup_logging
from notifications.router import router as notifications
from users.router import router as users

setup_logging()
app = FastAPI(lifespan=lifespan)

app.include_router(users)
app.include_router(notifications)
