import argparse
import json
import os

import httpx
from pydantic import ValidationError

from . import audit, comments, pick


def main() -> None:
    parser = argparse.ArgumentParser(
        description="TikTok Web tools for public accounts and videos."
    )
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser(
        name="audit", help="Summarize a profile and one page of posts"
    ).add_argument("handle")
    for name in ("comments", "giveaway"):
        sub = commands.add_parser(name=name)
        sub.add_argument("post")
        sub.add_argument("--max-pages", type=int, default=5)
        if name == "giveaway":
            sub.add_argument("--word", required=True)
            sub.add_argument(
                "--deadline",
                type=int,
                required=True,
                help="Inclusive UTC Unix timestamp in seconds",
            )
    args = parser.parse_args()
    key = os.environ.get("HERASCRAPE_API_KEY")
    if not key:
        parser.error("Set HERASCRAPE_API_KEY.")
    try:
        with httpx.Client(headers={"x-api-key": key}, timeout=30) as client:
            if args.command == "audit":
                print(
                    audit(client=client, handle=args.handle).model_dump_json(indent=2)
                )
                return
            rows = comments(client=client, post=args.post, max_pages=args.max_pages)
            if args.command == "giveaway":
                print(
                    pick(
                        rows=rows, word=args.word, deadline=args.deadline
                    ).model_dump_json(indent=2)
                )
            else:
                print(
                    json.dumps(
                        [row.model_dump() for row in rows], ensure_ascii=False, indent=2
                    )
                )
    except httpx.HTTPStatusError as exc:
        parser.error(
            f"HeraScrape returned HTTP {exc.response.status_code}. No result produced."
        )
    except (
        httpx.RequestError,
        ValidationError,
        KeyError,
        TypeError,
        AttributeError,
        json.JSONDecodeError,
    ):
        parser.error("Incomplete API response. No result produced.")
    except ValueError as exc:
        parser.error(str(exc))
