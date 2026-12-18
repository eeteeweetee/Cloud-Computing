from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

import models
import schemas
from database import get_db
from rules import activity_key, post_status, reaction_counts, utc_now
from security import get_current_user

router = APIRouter(dependencies=[Depends(get_current_user)])


def find_post(db, post_id):
    post = db.get(models.Post, post_id)
    if post is None:
        raise HTTPException(404, "Post not found")
    return post


def live_post(db, post_id, now):
    post = find_post(db, post_id)
    if post_status(post.expires_at, now) == "Expired":
        raise HTTPException(409, "Post has expired")
    return post


def comment_details(comment):
    return {"id": comment.id, "author": comment.author.email,
            "body": comment.body, "created_at": comment.created_at}


def counts(post):
    return reaction_counts([reaction.value for reaction in post.reactions])


def post_details(post, now):
    return {
        "id": post.id,
        "author": post.author.email,
        "title": post.title,
        "body": post.body,
        "topics": [item.topic for item in post.topics],
        "created_at": post.created_at,
        "expires_at": post.expires_at,
        "status": post_status(post.expires_at, now),
        **counts(post),
        "comments": [comment_details(comment) for comment in post.comments]
    }


def matching_posts(db, topic, status, now):
    query = db.query(models.Post)
    if topic:
        query = query.filter(models.Post.topics.any(topic=topic))
    if status == "Live":
        query = query.filter(models.Post.expires_at > now)
    elif status == "Expired":
        query = query.filter(models.Post.expires_at <= now)
    return query.order_by(models.Post.id).all()


@router.post("/posts", response_model=schemas.PostResponse, status_code=201)
def create_post(data: schemas.PostCreate, current_user=Depends(get_current_user),
                db: Session = Depends(get_db), now: datetime = Depends(utc_now)):
    expiry = data.expires_at.astimezone(timezone.utc)
    if expiry <= now:
        raise HTTPException(422, "Expiry must be in the future")

    post = models.Post(author_id=current_user.id, title=data.title, body=data.body,
                       created_at=now, expires_at=expiry)
    post.topics = [models.PostTopic(topic=name) for name in sorted(set(data.topics))]
    db.add(post)
    db.commit()
    db.refresh(post)
    return post_details(post, now)


@router.get("/posts", response_model=list[schemas.PostResponse])
def get_posts(topic: schemas.Topic | None = None, status: schemas.Status | None = None,
              db: Session = Depends(get_db), now: datetime = Depends(utc_now)):
    return [post_details(post, now) for post in matching_posts(db, topic, status, now)]


@router.get("/posts/{post_id}", response_model=schemas.PostResponse)
def get_post(post_id: int, db: Session = Depends(get_db), now: datetime = Depends(utc_now)):
    return post_details(find_post(db, post_id), now)


@router.put("/posts/{post_id}/reaction", response_model=schemas.Counts)
def react(post_id: int, data: schemas.ReactionInput, current_user=Depends(get_current_user),
          db: Session = Depends(get_db), now: datetime = Depends(utc_now)):
    post = live_post(db, post_id, now)
    if post.author_id == current_user.id:
        raise HTTPException(403, "You cannot react to your own post")

    # SQLite replaces the value in the existing row if this user voted before.
    statement = insert(models.Reaction).values(post_id=post_id, user_id=current_user.id,
                                               value=data.value)
    db.execute(statement.on_conflict_do_update(
        index_elements=["post_id", "user_id"], set_={"value": data.value}
    ))
    db.commit()
    db.refresh(post)
    return counts(post)


@router.post("/posts/{post_id}/comments", response_model=schemas.CommentResponse, status_code=201)
def add_comment(post_id: int, data: schemas.CommentCreate, current_user=Depends(get_current_user),
                db: Session = Depends(get_db), now: datetime = Depends(utc_now)):
    live_post(db, post_id, now)
    comment = models.Comment(post_id=post_id, body=data.body,
                             author_id=current_user.id, created_at=now)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment_details(comment)


@router.get("/topics/{topic}/most-active", response_model=list[schemas.PostResponse])
def most_active(topic: schemas.Topic, db: Session = Depends(get_db),
                now: datetime = Depends(utc_now)):
    posts = matching_posts(db, topic, "Live", now)
    if not posts:
        return []
    return [max((post_details(post, now) for post in posts), key=activity_key)]
