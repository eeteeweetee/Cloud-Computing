from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from database import get_db
from models import User
from security import SECRET_KEY, password_context

POST = {"title": "Cloud", "body": "Why use containers?", "topics": ["Tech"],
        "expires_at": "2030-01-02T00:00:00Z"}


def credentials(name):
    return {"email": name + "@example.com", "password": "example-test-password"}


def register(client, name):
    data = credentials(name)
    result = client.post("/auth/register", json=data)
    assert result.status_code == 201
    assert result.json() == {"id": result.json()["id"], "email": data["email"]}
    assert isinstance(result.json()["id"], int)


def login(client, name):
    response = client.post("/auth/login", json=credentials(name))
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    token = response.json()["access_token"]
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    assert payload["sub"] == credentials(name)["email"]
    assert payload["exp"] > datetime.now(timezone.utc).timestamp()
    return {"Authorization": "Bearer " + token}


def account(client, name):
    register(client, name)
    return login(client, name)


def create(client, headers, **changes):
    response = client.post("/posts", headers=headers, json={**POST, **changes})
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["status"] == "Live"
    return "/posts/" + str(body["id"])


def vote(client, path, headers, value="like"):
    return client.put(path + "/reaction", headers=headers, json={"value": value})


def comment(client, path, headers, body):
    return client.post(path + "/comments", headers=headers, json={"body": body})


def test_piazza_scenario(client, clock):
    names = ["olga", "nick", "mary", "nestor"]
    for name in names:
        register(client, name)
    olga, nick, mary, nestor = [login(client, name) for name in names]
    assert client.post("/posts", json=POST).status_code == 401

    paths = [create(client, user, title=title) for user, title in
             [(olga, "Containers"), (nick, "VMs"), (mary, "Pods")]]
    tech = "/posts?topic=Tech"
    initial = client.get(tech, headers=olga).json()
    assert len(initial) == 3
    assert [p["author"] for p in initial] == [credentials(n)["email"] for n in names[:3]]
    for post in initial:
        assert post["likes"] == post["dislikes"] == 0
        assert post["comments"] == []
        assert datetime.fromisoformat(post["expires_at"]) == clock[0] + timedelta(days=1)

    _, nick_post, mary_post = paths
    for user in [nick, olga]:
        assert vote(client, mary_post, user).status_code == 200
    assert vote(client, nick_post, nestor).json() == {"likes": 1, "dislikes": 0}
    assert vote(client, mary_post, nestor, "dislike").json() == {"likes": 2, "dislikes": 1}
    assert vote(client, mary_post, mary).status_code == 403

    expected = []
    for name, user in [("nick", nick), ("olga", olga)]:
        for text in ["Good question", "What about storage?"]:
            response = comment(client, mary_post, user, text)
            assert response.status_code == 201
            item = response.json()
            assert item["author"] == credentials(name)["email"]
            assert item["body"] == text
            assert datetime.fromisoformat(item["created_at"]) == clock[0]
            expected.append(item)
    posts = client.get(tech, headers=nick).json()
    assert [(p["likes"], p["dislikes"]) for p in posts] == [(0, 0), (1, 0), (2, 1)]
    assert posts[2]["comments"] == expected

    health = create(client, nestor, topics=["Health"], expires_at="2030-01-01T01:00:00Z")
    stored = client.get(health, headers=mary).json()
    assert stored["author"] == "nestor@example.com"
    assert client.get("/posts?topic=Health", headers=mary).json() == [stored]
    reply = comment(client, health, mary, "Interesting")
    assert reply.status_code == 201
    clock[0] += timedelta(hours=2)
    assert vote(client, health, mary).status_code == 409
    assert comment(client, health, mary, "Late").status_code == 409
    expired = dict(stored, status="Expired", comments=[reply.json()])
    assert client.get(health, headers=olga).json() == expired
    assert client.get("/posts?topic=Health&status=Expired", headers=mary).json() == [expired]
    assert client.get("/posts?topic=Sport&status=Expired", headers=mary).json() == []
    assert client.get("/topics/Tech/most-active", headers=nestor).json() == [posts[2]]


def test_accounts(client):
    assert client.get("/health").json()["status"] == "ok"
    data = credentials("nick")
    assert client.post("/auth/login", json=data).status_code == 401
    register(client, "nick")
    assert client.post("/auth/register", json=data).status_code == 409
    assert client.post("/auth/login", json=dict(data, password="wrong")).status_code == 401
    invalid = client.post("/auth/register", json=dict(data, email="bad"))
    assert invalid.status_code == 422 and data["password"] not in invalid.text
    session = client.app.dependency_overrides[get_db]()
    try:
        user = next(session).query(User).one()
        assert user.hashed_password != data["password"]
        assert password_context.verify(data["password"], user.hashed_password)
    finally:
        session.close()


def test_auth_required(client):
    for method, url, body in [
        ("GET", "/posts", None), ("GET", "/posts/1", None),
        ("POST", "/posts", POST), ("PUT", "/posts/1/reaction", {"value": "like"}),
        ("POST", "/posts/1/comments", {"body": "Hi"}),
        ("GET", "/topics/Tech/most-active", None)
    ]:
        assert client.request(method, url, json=body).status_code == 401
    register(client, "mary")
    payload = {"sub": "mary@example.com", "exp": 1}
    for token in ["broken", jwt.encode(payload, SECRET_KEY, algorithm="HS256"),
                  jwt.encode({"sub": payload["sub"]}, SECRET_KEY, algorithm="HS256"),
                  jwt.encode(dict(payload, exp=4102444800), "x" * 40, algorithm="HS256")]:
        assert client.get("/posts", headers={"Authorization": "Bearer " + token}).status_code == 401


def test_validation_and_missing(client):
    user = account(client, "mary")
    for change in [{"title": "  "}, {"body": "\t"}, {"topics": []}, {"topics": ["tech"]},
                   {"expires_at": "2030-01-01T00:00:00Z"}, {"expires_at": "2029-01-01T00:00:00Z"},
                   {"expires_at": "2031-01-01T00:00:00"}, {"expires_at": 2000000000},
                   {"author_id": 5}]:
        assert client.post("/posts", headers=user, json={**POST, **change}).status_code == 422
    assert client.get("/posts", headers=user).json() == []
    for path in ["/posts?topic=Games", "/posts?status=live", "/topics/Other/most-active"]:
        assert client.get(path, headers=user).status_code == 422
    assert client.get("/posts/999", headers=user).status_code == 404
    assert vote(client, "/posts/999", user).status_code == 404
    assert comment(client, "/posts/999", user, "Hi").status_code == 404
    path = create(client, user)
    assert comment(client, path, user, "  ").status_code == 422
    assert vote(client, path, user, "love").status_code == 422
    assert client.get(path, headers=user).json()["comments"] == []


def test_switch_and_expiry(client, clock):
    owner = account(client, "nick")
    other = account(client, "mary")
    path = create(client, owner, topics=["Tech", "Politics", "Tech"],
                  expires_at="2030-01-01T03:00:00+02:00")
    post = client.get(path, headers=other).json()
    assert post["topics"] == ["Politics", "Tech"]
    assert post["expires_at"] == "2030-01-01T01:00:00Z"
    for topic in post["topics"]:
        assert client.get("/posts?topic=" + topic, headers=other).json() == [post]
    clock[0] += timedelta(hours=1) - timedelta(microseconds=1)
    for value, likes in [("like", 1), ("like", 1), ("dislike", 0), ("like", 1)]:
        result = vote(client, path, other, value)
        assert result.status_code == 200
        assert result.json() == {"likes": likes, "dislikes": 1 - likes}
    reply = comment(client, path, owner, "My update")
    assert reply.status_code == 201
    for _ in range(2):
        clock[0] += timedelta(microseconds=1)
        assert vote(client, path, owner).status_code == 409
        assert vote(client, path, other).status_code == 409
        assert vote(client, path, other, "dislike").status_code == 409
        assert comment(client, path, owner, "Too late").status_code == 409
        assert client.get("/posts?status=Live", headers=other).json() == []
        assert client.get("/posts", headers=other).json() == [
            dict(post, status="Expired", likes=1, comments=[reply.json()])]


def test_ranking_ties(client, clock):
    user = account(client, "olga")
    other = account(client, "mary")
    url = "/topics/Tech/most-active"

    def winner():
        result = client.get(url, headers=user)
        assert result.status_code == 200
        return result.json()

    assert winner() == []
    first = create(client, user, expires_at="2030-01-01T00:01:00Z")
    second = create(client, user)
    assert comment(client, second, user, "Not a vote").status_code == 201
    assert winner() == [client.get(first, headers=user).json()]
    clock[0] += timedelta(seconds=1)
    newest = create(client, other)
    assert winner() == [client.get(newest, headers=user).json()]
    assert vote(client, first, other, "dislike").status_code == 200
    assert winner() == [client.get(first, headers=user).json()]
    clock[0] += timedelta(minutes=1)
    assert winner() == [client.get(newest, headers=user).json()]
    clock[0] += timedelta(days=1)
    assert winner() == []


def test_reopen(app_factory):
    with TestClient(app_factory()) as first:
        owner = account(first, "olga")
        voter = account(first, "nick")
        path = create(first, owner)
        assert vote(first, path, voter).status_code == 200
        assert comment(first, path, owner, "Saved").status_code == 201
        saved = first.get(path, headers=voter).json()
    with TestClient(app_factory()) as second:
        assert second.get(path, headers=voter).json() == saved
        assert second.get("/posts", headers=login(second, "olga")).json() == [saved]
