# Piazza

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m uvicorn main:app --reload
```

On Windows use `py -3.12 -m venv .venv`, then `.venv\Scripts\Activate.ps1` and the same pip command.
Set `$env:JWT_SECRET = python -c "import secrets; print(secrets.token_hex(32))"` before running Uvicorn.

Keep the same secret across restarts. The app reads environment variables directly.
`DATABASE_URL` defaults to `sqlite:///./piazza.db` in the working directory.
Open http://127.0.0.1:8000/docs to try requests. Run `python -m pytest -q` from this folder.

## API

Use the JSON examples in Swagger. Register and log in with the same body, e.g.
`{"email":"olga@example.com","password":"example-test-password"}`.
Registration returns an integer id and email. Login returns access_token and token_type.
Paste just the access token into **Authorize**. The token lasts 30 minutes.

Send `POST /posts` with a future expiry, for example

```json
{"title":"Storage","body":"How do volumes work?","topics":["Tech","Sport"],"expires_at":"2035-06-01T12:00:00Z"}
```

The response adds id, author email, created_at, status, likes, dislikes and comments.
Times are UTC. Use the returned ID in `GET /posts/1`. Browse with `GET /posts`
or `GET /posts?topic=Tech&status=Live`. Topics are Politics, Health, Sport and Tech.
Omit status to include Live and Expired posts.

* a second account can send `PUT /posts/1/reaction` with `{"value":"like"}` or `{"value":"dislike"}`. The result contains likes and dislikes.
* Send `POST /posts/1/comments` with `{"body":"Try a named volume"}`. The result contains id, author email, body and created_at.
* `GET /topics/Tech/most-active` returns a list with the winning live post or an empty list.
* `GET /health` is public and includes status and version.

Save a fresh run with `python -m pytest -v > pytest-output.txt 2>&1`.
The included output records a blockeed attempt. The full suite still needs a run with dependencies installed.


