import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from db import User, get_db

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "60"))
ALGORITHM = "HS256"

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is not set. Add it to your .env file.")

password_hash = PasswordHash.recommended()  # argon2

# Tells FastAPI (and the /docs page) that tokens come from POST /login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def hash_password(password):
    return password_hash.hash(password)


def verify_password(password, hashed):
    return password_hash.verify(password, hashed)


def create_token(user_id):
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    payload = {"sub": str(user_id), "exp": expires}
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    not_authorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise not_authorized

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise not_authorized
    return user
