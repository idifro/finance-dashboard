from fastapi import APIRouter

from app.api.v1 import auth, passwords, transactions, uploads

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(uploads.router)
router.include_router(passwords.router)
router.include_router(transactions.router)
