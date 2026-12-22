# TikTok scraper for Python — account audit, comment export and giveaway picker

[![CI](https://github.com/herascrape/tiktok-scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/herascrape/tiktok-scraper/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Get a creator's median video views, export public comments as JSON or draw a winner from a TikTok giveaway. All three commands use [HeraScrape TikTok Web](https://herascrape.com/tiktok?utm_source=github&utm_medium=repo&utm_campaign=tiktok-scraper). You need a HeraScrape API key. You can leave your TikTok password and browser cookies out of the process.

## Install

Use Python 3.10 or newer. [Create a HeraScrape key](https://herascrape.com/register), then set it in your shell or secret manager. Keep your key out of source control.

```sh
python -m pip install git+https://github.com/herascrape/tiktok-scraper.git
export HERASCRAPE_API_KEY="your-key"
tiktok-scraper --help
```

| Task | TikTok Web requests | Standard cost |
|---|---|---|
| Profile audit | One profile and one page of posts | $0.001 for both |
| Comment export | One per page, up to five by default | Up to $0.0025 by default |
| Giveaway | One per page, up to five by default | Up to $0.0025 by default |

[Pricing](https://herascrape.com/tiktok/pricing) is per successful call. A run that stops early can still incur charges for completed pages. The source code is MIT licensed.

## Audit a public TikTok account

```sh
tiktok-scraper audit @jakepaul
```

Look at `posts_with_views` alongside `median_views`. A measured zero counts. A missing counter does not. The sample covers one page of distinct posts and may include older pinned videos. The command stops after the profile request if the account reports that it is private.

## Export visible comments

Copy the digits after `/video/` in a post URL. Replace the example ID with your own.

```sh
tiktok-scraper comments 7720120014124125447 --max-pages 10 > comments.json
```

The output contains the comment ID, text, creation time in Unix seconds and available author IDs. Keep exports private. Replies and community-flagged comments are outside this sample. See the [comments reference](https://herascrape.com/docs/api/tiktok-api/comments) if you need the standard API's folded section.

## Pick a giveaway winner

Suppose the rules say one entry per account, the word “oat” must appear in a top-level comment and entries close at midnight UTC on 1 January 2027.

```sh
tiktok-scraper giveaway 7720120014124125447 --word oat --deadline 1798761600 --max-pages 10
```

Replace the deadline with your closing time in Unix seconds. Matching ignores case and respects word boundaries. “Oat!” qualifies and “boat” does not. An entry at the deadline qualifies. Each stable user ID gets one chance, represented by its earliest qualifying comment.

The draw uses Python's secure random generator. Save the output because repeating the command makes a new draw. The picker stops if a cursor repeats, the page budget runs out, or a qualifying comment lacks a stable account ID. TikTok can change what is visible during pagination. Review your entry rules before using a live thread for a draw.

## Use as a library

```python
import os
import httpx
from tiktok_scrapers import audit

with httpx.Client(
    headers={"x-api-key": os.environ["HERASCRAPE_API_KEY"]}, timeout=30
) as client:
    report = audit(client=client, handle="jakepaul")
    print(report.model_dump_json(indent=2))
```

## Related projects

- [TikTok Web reference](https://herascrape.com/docs/api/tiktok)
- [HeraScrape Python and JavaScript SDKs](https://github.com/herascrape/herascrape)
- [Instagram scraper](https://github.com/herascrape/instagram-scraper)

## Development

Run `uv sync --locked`, then `uv run pytest`, `uv run pyright`, `uv run ruff check .` and `uv run ruff format --check .`. Tests use simulated HTTP responses and require no API key.
