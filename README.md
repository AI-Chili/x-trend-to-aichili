# x-trend-to-aichili

Real-time X social listening powered by [TwitterAPI.io](https://twitterapi.io/?ref=kel8vy39) paired with `$0` pre-flight AI video budget quoting and multi-model rendering on [AI Chili](https://aichili.ai).

> **Disclosure:** AI Chili participates in the [TwitterAPI.io Community Rewards](https://twitterapi.io/?ref=kel8vy39) program and receives API credits for sharing technical tutorials and open-source integrations using TwitterAPI.io. Referral link: `https://twitterapi.io/?ref=kel8vy39` (share code: `kel8vy39`).

---

## Why we built this

At [AI Chili](https://aichili.ai), we run a 5-model cinematic video generation platform (`h3-vdn`, `wan3.0-video`, `seedance-2.5`, `minimax-h3-gmi`, `avatar-talk`) and the [OnlyChili Cinema](https://onlychili.aichili.ai) serialized short-drama ecosystem (80% creator split across 47 languages).

When a new AI filmmaking technique, camera-motion trick, or short-drama format starts moving on X, we want two things fast:

1. **Cheap, high-signal read access to X** without burning `$0.005/post` on official X pay-per-use read endpoints (or managing brittle headless browser scrapers just to check daily conversations).
2. **Zero-surprise GPU render budgeting** before generating a single 2K video frame, using AI Chili's `$0` pre-flight planner (`POST https://aichili.ai/api/v1/generations/plan`).

`x-trend-to-aichili` is a zero-dependency Python 3.10+ CLI that connects both halves in ~300 lines of stdlib Python:

```text
TwitterAPI.io (/twitter/tweet/advanced_search)
        │  ~$0.15 per 1,000 tweets (33.3x cheaper than official X API)
        ▼
Noise Filter + Engagement-Velocity Ranker
        │  drops retweets/giveaways, rewards replies & organic rate,
        │  auto-routes topics -> h3-vdn / wan3.0-video / seedance-2.5 / avatar-talk
        ▼
AI Chili OpenAPI 3.1 (POST /api/v1/generations/plan)
        │  $0 dry-run quote (exact total_credits, segments, latency)
        ▼
Copy-paste `npx -y aichili` CLI command, Streamable HTTP MCP, or opt-in `--execute`
```

---

## Quick start

Zero third-party packages required (Python 3.10+ stdlib only).

```bash
git clone https://github.com/AI-Chili/x-trend-to-aichili.git
cd x-trend-to-aichili
pip install -e .
```

### X read configuration

TwitterAPI.io has shut down. To opt into paid X reads, set `BLIPBIRD_API_KEY` in your environment.
The CLI then uses that key for `scan`, `account` and X status verification. Remove it to restore
the original configuration below (the retired service will still fail). The earlier examples
and benchmark table describe the original provider.

The scan estimate uses $0.30 per 1,000 search results, with a $0.00030 minimum
for each successful page, including an empty page. The JSON fields
`twitterapi_usd` and `twitterapi_latency_ms` are retained for consumers, with
`search_provider` identifying the selected service. Profile and ID lookups are billed
separately. Planning and execution flags do not control X read costs.

Original key settings:

```bash
# Get a key at https://twitterapi.io/?ref=kel8vy39
export TWITTERAPI_IO_KEY="your_twitterapi_io_key"

# Optional: get a chili_sk_* key (25 free sign-up credits) at https://aichili.ai/developers
export AICHILI_API_KEY="chili_sk_your_key"
```

Run a live 7-day trend scan with `$0` AI Chili budget quotes (spends **0** AI Chili credits unless you pass `--execute`):

```bash
x-trend-to-aichili scan --top 3 --since-days 7 --plan
```

---

## Measured live output

Captured directly from a live run on December 1, 2026 (`--since-days 7 --plan`, `$0.00` spent on AI Chili, `~$0.0036` on TwitterAPI.io):

```text
TwitterAPI.io search: 24 tweets in 3047 ms (est. $0.00360 vs $0.1200 official X API, 33.3x cheaper)
------------------------------------------------------------------------------
1. @ReadsWithOliver | likes=8714 replies=147 views=5825755 | score=10079.96
   Route: model=h3-vdn ratio=16:9 res=2k dur=5s
   $0 Plan (591 ms): 13 credits (1 segment(s), estimated=False)
   CLI: npx -y aichili generate --model h3-vdn --duration 5 --resolution 2k --ratio 16:9 --prompt '...'

2. @ViralOps_ | likes=1424 replies=31 views=85511 | score=2198.85
   Text: ...someone just dropped 137 cinematic camera movements for seedance 2.5 on github...
   Route: model=seedance-2.5 ratio=16:9 res=1080p dur=5s
   $0 Plan (585 ms): 89 credits (1 segment(s), estimated=False)
   CLI: npx -y aichili generate --model seedance-2.5 --duration 5 --resolution 1080p --ratio 16:9 --prompt '...'

3. @alibaba_cloud | likes=1880 replies=24 views=10312745 | score=2131.83
   Route: model=h3-vdn ratio=16:9 res=2k dur=5s
   $0 Plan (318 ms): 13 credits (1 segment(s), estimated=False)
```

Notice signal #2: the router spotted a trending camera-movement thread mentioning **Seedance 2.5**, routed it to AI Chili's `seedance-2.5` endpoint, and quoted exact spend (`89 credits`) at `$0` cost alongside our self-hosted 2K `h3-vdn` benchmark (`13 credits`, `318–591 ms` plan latency).

---

## Cost comparison (reads + planning)

| Workflow Step | TwitterAPI.io + AI Chili | Official X Pay-Per-Use Read |
|---|---|---|
| Read 1,000 tweets (`advanced_search`) | **$0.15** (`$0.00015`/tweet) | **$5.00** (`$0.005`/post) |
| Read 100,000 tweets / month (daily scans) | **$15.00 / mo** | **$500.00 / mo** |
| Pre-flight video credit quote (`generations/plan`) | **$0.00** (exact, non-estimated) | — |
| 5s 2K video render (`h3-vdn`, self-hosted B300 fleet) | **13 credits** (one-time packs never expire) | — |

---

## Commands

| Command | Endpoint Used | Purpose |
|---|---|---|
| `x-trend-to-aichili scan --top 3 --since-days 7 --plan` | `GET /twitter/tweet/advanced_search` + `POST /api/v1/generations/plan` | Rank fresh X threads and quote exact AI Chili render credits at `$0` cost |
| `x-trend-to-aichili account aichilivideo` | `GET /twitter/user/info` | Inspect follower count, status count, and account creation date |
| `x-trend-to-aichili verify-post --contains kel8vy39 <url...>` | `GET /twitter/tweets` (with `t.co` expansion) + HTTP GET | Confirm live posts still carry a target link or code |

---

## Three real gotchas we hit while building this

1. **`queryType=Top` without `since:YYYY-MM-DD` pulls ancient viral threads.** Our first live run without a date window returned a 2024 OpenAI Sora announcement alongside fresh 2026 posts. Adding `--since-days 7` (appending `since:YYYY-MM-DD` in UTC) solved it immediately.
2. **X rewrites links in `text` to `t.co`.** If you inspect or verify posts via `GET /twitter/tweets`, checking only `tweet["text"]` misses destination URLs. `expand_tweet_text()` appends `entities.urls[].expanded_url` before matching.
3. **Keep write actions human-gated.** We use TwitterAPI.io strictly for high-volume read intelligence and profile checks. Automated unsolicited replies quickly trip platform anti-spam enforcement, so `--execute` on AI Chili video generation is opt-in and publishing remains human-reviewed.

---

## Connecting to Claude Code, Cursor, or OpenAI Agents via MCP

AI Chili ships a remote Streamable HTTP MCP server at `https://aichili.ai/mcp` (see [`examples/mcp-config.json`](examples/mcp-config.json)), plus official CLI packages:

- **MCP Server:** `https://aichili.ai/mcp` (or `npx -y @aichili/mcp`)
- **CLI:** `npx -y aichili` · `brew install AI-Chili/tap/aichili`
- **Python SDK:** [`AI-Chili/aichili-python`](https://github.com/AI-Chili/aichili-python)
- **OpenAPI 3.1 Spec & Pricing:** [aichili.ai/openapi.json](https://aichili.ai/openapi.json) · [aichili.ai/pricing.md](https://aichili.ai/pricing.md) · [aichili.ai/developers](https://aichili.ai/developers)
- **Creator Monetization (80% Split):** [OnlyChili Cinema](https://onlychili.aichili.ai)
- **TwitterAPI.io Referral:** [https://twitterapi.io/?ref=kel8vy39](https://twitterapi.io/?ref=kel8vy39)

---

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
