"""Small, bounded reads of public TikTok Web data."""

import re
import secrets
from statistics import median
from typing import Any

import httpx
from pydantic import BaseModel

BASE = "https://api.herascrape.com/tiktok_web"


class Profile(BaseModel):
    uniqueId: str
    privateAccount: bool = False


class Counters(BaseModel):
    followerCount: int | None = None


class Info(BaseModel):
    user: Profile
    stats: Counters


class Metrics(BaseModel):
    playCount: int | None = None


class Post(BaseModel):
    id: str
    stats: Metrics | None = None


class Posts(BaseModel):
    itemList: list[Post] | None


class Audit(BaseModel):
    handle: str
    followers: int | None
    sampled_posts: int
    posts_with_views: int
    median_views: float | None


class Author(BaseModel):
    uid: str
    unique_id: str | None = None


class Comment(BaseModel):
    cid: str
    user: Author | None = None
    text: str
    create_time: int


class Page(BaseModel):
    comments: list[Comment] | None
    has_more: bool
    cursor: str | int | None = None


def read(
    *, client: httpx.Client, path: str, cursor: str | None = None
) -> dict[str, Any]:
    response = client.get(
        url=BASE + path, params={"cursor": cursor} if cursor is not None else {}
    )
    response.raise_for_status()
    body: dict[str, Any] = response.json()
    data: dict[str, Any] = body["data"]
    if data.get("status_code", data.get("statusCode", 0)) not in (0, "0"):
        raise ValueError("TikTok returned an unavailable result.")
    return data


def audit(*, client: httpx.Client, handle: str) -> Audit:
    name = handle.removeprefix("@")
    if not re.fullmatch(pattern=r"[a-zA-Z0-9_.]{1,24}", string=name) or name in (
        ".",
        "..",
    ):
        raise ValueError("Expected a TikTok username.")
    path = f"/users/{name}"
    info = Info.model_validate(obj=read(client=client, path=path)["userInfo"])
    if info.user.privateAccount:
        raise ValueError("Private account. Skipped the posts request.")
    posts = Posts.model_validate(obj=read(client=client, path=path + "/posts"))
    unique = {post.id: post for post in posts.itemList or []}
    views = [
        p.stats.playCount
        for p in unique.values()
        if p.stats and p.stats.playCount is not None
    ]
    return Audit(
        handle=info.user.uniqueId,
        followers=info.stats.followerCount,
        sampled_posts=len(unique),
        posts_with_views=len(views),
        median_views=median(data=views) if views else None,
    )


def comments(*, client: httpx.Client, post: str, max_pages: int = 5) -> list[Comment]:
    if not re.fullmatch(pattern="[0-9]{1,22}", string=post) or max_pages < 1:
        raise ValueError("Expected a numeric post ID and a positive page budget.")
    cursor = None
    seen: set[str] = set()
    rows: dict[str, Comment] = {}
    for _ in range(max_pages):
        page = Page.model_validate(
            obj=read(client=client, path=f"/posts/{post}/comments", cursor=cursor)
        )
        for row in page.comments or []:
            if not row.cid:
                raise ValueError("Missing comment ID.")
            rows.setdefault(row.cid, row)
        if not page.has_more:
            return list(rows.values())
        cursor = str(page.cursor) if page.cursor is not None else ""
        if not cursor or cursor in seen:
            raise ValueError("Incomplete thread. Missing or repeated cursor.")
        seen.add(cursor)
    raise ValueError("More comments remain. Raise --max-pages before drawing.")


def pick(*, rows: list[Comment], word: str, deadline: int) -> Comment:
    if not word.strip() or deadline <= 0:
        raise ValueError("Provide an entry phrase and a deadline in Unix seconds.")
    entries: dict[str, Comment] = {}
    pattern = r"(?<!\w)" + re.escape(pattern=word.strip().casefold()) + r"(?!\w)"
    for row in sorted(rows, key=lambda row: row.create_time):
        if row.create_time > deadline or not re.search(
            pattern=pattern, string=row.text.casefold()
        ):
            continue
        if not row.user or not row.user.uid or row.user.uid == "0":
            raise ValueError(
                "An eligible comment has no stable user ID. Review the export."
            )
        entries.setdefault(row.user.uid, row)
    if not entries:
        raise ValueError("No eligible comments.")
    return secrets.choice(seq=list(entries.values()))
