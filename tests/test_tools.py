import httpx
import pytest

from tiktok_scrapers import audit, comments, pick


def test_audit_keeps_zero_and_deduplicates_posts() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/tiktok_web/users/creator":
            return httpx.Response(
                status_code=200,
                json={
                    "data": {
                        "userInfo": {
                            "user": {"uniqueId": "creator", "privateAccount": False},
                            "stats": {"followerCount": 12},
                        }
                    }
                },
            )
        assert request.url.path == "/tiktok_web/users/creator/posts"
        return httpx.Response(
            status_code=200,
            json={
                "data": {
                    "itemList": [
                        {"id": "42", "stats": {"playCount": 2}},
                        {"id": "42", "stats": {"playCount": 2}},
                        {"id": "43", "stats": {"playCount": 0}},
                        {"id": "44"},
                    ]
                }
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler=handle)) as client:
        report = audit(client=client, handle="@creator")
    assert (
        report.sampled_posts == 3
        and report.posts_with_views == 2
        and report.median_views == 1
    )


def test_giveaway_filters_before_deduplicating_and_refuses_partial_pages() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/tiktok_web/posts/22/comments"
        first = "cursor" not in request.url.params
        if not first:
            assert request.url.params["cursor"] == "9007199254740993"
        data = (
            [("1", "boat", 1, "10"), ("2", "OAT!", 2, "10")]
            if first
            else [("3", "oat", 3, "10"), ("4", "oat", 5, "11")]
        )
        return httpx.Response(
            status_code=200,
            json={
                "data": {
                    "comments": [
                        {
                            "cid": cid,
                            "text": text,
                            "create_time": ts,
                            "user": {"uid": uid},
                        }
                        for cid, text, ts, uid in data
                    ],
                    "has_more": int(first),
                    "cursor": 9007199254740993,
                }
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler=handle)) as client:
        with pytest.raises(ValueError, match="More comments"):
            comments(client=client, post="22", max_pages=1)
        rows = comments(client=client, post="22", max_pages=2)
        assert pick(rows=rows, word="oat", deadline=4).cid == "2"


def test_repeated_cursor_cannot_produce_winner() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200, json={"data": {"comments": [], "has_more": 1, "cursor": 0}}
        )

    with (
        httpx.Client(transport=httpx.MockTransport(handler=handle)) as client,
        pytest.raises(ValueError, match="repeated cursor"),
    ):
        comments(client=client, post="22")
