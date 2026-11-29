import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.database import STORAGE_DIR
from app.book import router as book_router
from app.borrowing import router as borrowing_router
from app.users import router as user_router
app=FastAPI()
os.makedirs(os.path.join(STORAGE_DIR, "uploads"), exist_ok=True)
app.mount("/uploads", StaticFiles(directory=os.path.join(STORAGE_DIR, "uploads")), name="uploads")
os.makedirs(os.path.join(STORAGE_DIR, "avatars"), exist_ok=True)
app.mount("/avatars",StaticFiles(directory=os.path.join(STORAGE_DIR, "avatars")),name="avatars")
app.include_router(user_router)
app.include_router(book_router)
app.include_router(borrowing_router)
