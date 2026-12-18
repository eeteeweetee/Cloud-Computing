from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


def post_status(expires_at, now):
    if now >= expires_at:
        return "Expired"
    return "Live"


def reaction_counts(values):
    return {"likes": values.count("like"), "dislikes": values.count("dislike")}


def activity_key(post):
    # max() prefers the smaller ID when the first two values match.
    return post["likes"] + post["dislikes"], post["created_at"], -post["id"]
