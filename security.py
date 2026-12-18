import os
from datetime import timedelta

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from database import get_db
from models import User
from rules import utc_now

SECRET_KEY = os.environ["JWT_SECRET"]
if len(SECRET_KEY) < 32:
    raise RuntimeError("Set JWT_SECRET to at least 32 random characters")

ALGORITHM = "HS256"
password_context = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(email):
    expires = utc_now() + timedelta(minutes=30)
    return jwt.encode({"sub": email, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    if credentials is None:
        raise HTTPException(401, "Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY,
                             algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    except (jwt.InvalidTokenError, TypeError, OverflowError):
        raise HTTPException(401, "Invalid token")

    user = db.query(User).filter(User.email == payload["sub"]).first()
    if user is None:
        raise HTTPException(401, "User not found")
    return user
