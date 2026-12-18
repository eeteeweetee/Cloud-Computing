from datetime import datetime, timedelta, timezone

import pytest

from rules import activity_key, post_status, reaction_counts


@pytest.mark.parametrize("offset, expected", [(-1, "Live"), (0, "Expired"), (1, "Expired")])
def test_expiry(offset, expected):
    end = datetime(2030, 1, 1, tzinfo=timezone.utc)
    assert post_status(end, end + timedelta(microseconds=offset)) == expected


def test_counts():
    assert reaction_counts([]) == {"likes": 0, "dislikes": 0}
    assert reaction_counts(["dislike", "like", "like"]) == {"likes": 2, "dislikes": 1}


def test_ranking():
    first = {"id": 1, "likes": 1, "dislikes": 1, "created_at": 10}
    second = dict(first, id=2, comments=["one", "two"])
    assert activity_key(first) > activity_key(second)
    second["created_at"] = 11
    assert activity_key(second) > activity_key(first)
    second["dislikes"] = 0
    assert activity_key(first) > activity_key(second)
