from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import schemas
from database import get_db
from models import User
from security import create_access_token, password_context

router = APIRouter()


@router.post("/register", response_model=schemas.UserResponse, status_code=201)
def register(data: schemas.Credentials, db: Session = Depends(get_db)):
    user = User(email=data.email.lower(), hashed_password=password_context.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered")
    db.refresh(user)
    return user


@router.post("/login", response_model=schemas.TokenResponse)
def login(data: schemas.Credentials, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if user is None or not password_context.verify(data.password, user.hashed_password):
        raise HTTPException(401, "Invalid email or password")
    return {"access_token": create_access_token(user.email), "token_type": "bearer"}
