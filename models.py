from datetime import timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, TypeDecorator
from sqlalchemy.orm import relationship

from database import Base


class UTCDateTime(TypeDecorator):
    # SQLite drops the timezone. Store UTC and put the timezone back on reads.
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)


class Post(Base):
    __tablename__ = "posts"
    id = Column(Integer, primary_key=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    body = Column(String, nullable=False)
    created_at = Column(UTCDateTime, nullable=False)
    expires_at = Column(UTCDateTime, nullable=False)

    author = relationship("User", lazy="joined")
    topics = relationship("PostTopic", lazy="selectin", order_by="PostTopic.topic")
    reactions = relationship("Reaction", lazy="selectin")
    comments = relationship("Comment", lazy="selectin", order_by="Comment.id")


class PostTopic(Base):
    __tablename__ = "post_topics"
    post_id = Column(Integer, ForeignKey("posts.id"), primary_key=True)
    topic = Column(String, primary_key=True)


class Reaction(Base):
    __tablename__ = "reactions"
    # The two columns together allow only one vote from each user per post.
    post_id = Column(Integer, ForeignKey("posts.id"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    value = Column(String, nullable=False)


class Comment(Base):
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=False)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    body = Column(String, nullable=False)
    created_at = Column(UTCDateTime, nullable=False)
    author = relationship("User", lazy="joined")
