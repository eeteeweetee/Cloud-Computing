from typing import Annotated, Literal

from pydantic import (AwareDatetime, BaseModel, ConfigDict, EmailStr, Field,
                      StringConstraints, field_validator)

Topic = Literal["Politics", "Health", "Sport", "Tech"]
Status = Literal["Live", "Expired"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Request):
    email: EmailStr = Field(examples=["olga@example.com"])
    password: str = Field(min_length=1, examples=["example-test-password"])

    @field_validator("password")
    @classmethod
    def check_password(cls, value):
        if not value.strip():
            raise ValueError("Enter a password")
        return value


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"]


class PostCreate(Request):
    title: Text = Field(examples=["Cloud computing"])
    body: Text = Field(examples=["Why use containers?"])
    topics: list[Topic] = Field(min_length=1, examples=[["Tech"]])
    expires_at: AwareDatetime = Field(examples=["2035-01-01T12:00:00Z"])

    @field_validator("expires_at", mode="before")
    @classmethod
    def check_timestamp(cls, value):
        if not isinstance(value, str) or ":" not in value:
            raise ValueError("Use an ISO timestamp with a timezone")
        return value


class ReactionInput(Request):
    value: Literal["like", "dislike"]


class Counts(BaseModel):
    likes: int
    dislikes: int


class CommentCreate(Request):
    body: Text = Field(examples=["They make deployment easier."])


class CommentResponse(BaseModel):
    id: int
    author: EmailStr
    body: str
    created_at: AwareDatetime


class PostResponse(Counts):
    id: int
    author: EmailStr
    title: str
    body: str
    topics: list[Topic]
    created_at: AwareDatetime
    expires_at: AwareDatetime
    status: Status
    comments: list[CommentResponse]
