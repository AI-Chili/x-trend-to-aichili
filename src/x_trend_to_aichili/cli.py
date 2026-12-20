"""CLI entry point for x-trend-to-aichili."""
from __future__ import annotations

import argparse
import datetime
import json
import sys
import urllib.request
from dataclasses import asdict
from typing import Any

from .aichili import AIChiliClient, build_cli_command
from .ranking import score_and_rank
from .twitterapi import TwitterAPIClient, expand_tweet_text, extract_status_id

DEFAULT_QUERY = '("AI video" OR "text to video" OR "AI short drama") min_faves:50 lang:en -is:retweet'


def apply_since_window(query: str, since_days: int) -> str:
    """Append a UTC since:YYYY-MM-DD operator unless the query already sets one."""
    if since_days <= 0 or "since:" in query.lower():
        return query
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=since_days)).strftime("%Y-%m-%d")
    return f"{query} since:{cutoff}"


def cmd_scan(args: argparse.Namespace) -> int:
    tw = TwitterAPIClient.from_env()
    effective_query = apply_since_window(args.query, args.since_days)
    search = tw.advanced_search(query=effective_query, query_type=args.query_type)
    signals = score_and_rank(search.tweets, top_n=args.top)

    ac = AIChiliClient()
    results: list[dict[str, Any]] = []
    for sig in signals:
        entry: dict[str, Any] = {"signal": asdict(sig), "plan": None, "execution": None}
        if args.plan and ac.api_key:
            try:
                plan = ac.plan_generation(
                    model_id=sig.recommended_model,
                    prompt=sig.creative_brief,
                    duration_s=sig.recommended_duration_s,
                    resolution=sig.recommended_resolution,
                    ratio=sig.recommended_ratio,
                )
                entry["plan"] = asdict(plan)
            except Exception as exc:
                entry["plan_error"] = str(exc)
        else:
            entry["cli_command"] = build_cli_command(
                sig.recommended_model,
                sig.creative_brief,
                duration_s=sig.recommended_duration_s,
                resolution=sig.recommended_resolution,
                ratio=sig.recommended_ratio,
            )

        if args.execute and len(results) == 0:
            job, job_ms = ac.create_generation(
                model_id=sig.recommended_model,
                prompt=sig.creative_brief,
                duration_s=sig.recommended_duration_s,
                resolution=sig.recommended_resolution,
                ratio=sig.recommended_ratio,
            )
            entry["execution"] = {"job": job, "latency_ms": job_ms}
        results.append(entry)

    summary = {
        "query": search.query,
        "query_type": search.query_type,
        "tweets_returned": len(search.tweets),
        "has_next_page": search.has_next_page,
        "search_provider": tw.provider,
        "twitterapi_latency_ms": search.latency_ms,
        "cost_comparison": asdict(search.cost),
        "top_signals": results,
    }

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    estimate = f"est. ${search.cost.twitterapi_usd:.5f}"
    if search.tweets:
        estimate += (f" vs ${search.cost.official_x_usd:.4f} official X API, "
                     f"{search.cost.savings_multiple:.1f}x cheaper")
    print(
        f"{tw.provider} search: {len(search.tweets)} tweets in {search.latency_ms:.0f} ms "
        f"({estimate})"
    )
    print("-" * 78)
    for idx, item in enumerate(results, 1):
        sig = item["signal"]
        print(f"{idx}. @{sig['author']} | likes={sig['likes']} replies={sig['replies']} views={sig['views']} | score={sig['engagement_score']}")
        print(f"   URL: {sig['url']}")
        print(f"   Text: {sig['text'][:140]}{'...' if len(sig['text']) > 140 else ''}")
        print(f"   Route: model={sig['recommended_model']} ratio={sig['recommended_ratio']} res={sig['recommended_resolution']} dur={sig['recommended_duration_s']}s")
        if item.get("plan"):
            p = item["plan"]
            print(f"   $0 Plan ({p['latency_ms']:.0f} ms): {p['total_credits']} credits ({p['segments']} segment(s), estimated={p['estimated']})")
            print(f"   CLI: {p['cli_command']}")
        elif item.get("plan_error"):
            print(f"   Plan note: {item['plan_error']}")
        else:
            print(f"   CLI: {item.get('cli_command')}")
    return 0


def cmd_account(args: argparse.Namespace) -> int:
    tw = TwitterAPIClient.from_env()
    user, latency_ms = tw.get_user_info(args.username)
    out = {
        "latency_ms": latency_ms,
        "userName": user.get("userName"),
        "name": user.get("name"),
        "followers": user.get("followers"),
        "following": user.get("following"),
        "statusesCount": user.get("statusesCount"),
        "createdAt": user.get("createdAt"),
        "isBlueVerified": user.get("isBlueVerified"),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_verify_post(args: argparse.Namespace) -> int:
    needle = args.contains
    tw: TwitterAPIClient | None = None
    all_ok = True
    for url in args.urls:
        status_id = extract_status_id(url)
        if status_id:
            tw = tw or TwitterAPIClient.from_env()
            tweets, ms = tw.get_tweets_by_ids([status_id])
            if not tweets:
                print(f"[MISSING] {url} (not returned by /twitter/tweets in {ms:.0f} ms)")
                all_ok = False
                continue
            body = expand_tweet_text(tweets[0])
            ok = needle in body
            print(f"[{'OK' if ok else 'NO_MATCH'}] {url} (X API {ms:.0f} ms, contains={ok})")
            all_ok = all_ok and ok
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "x-trend-to-aichili/0.1.0"})
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    body = resp.read().decode("utf-8", errors="replace")
                ok = needle in body
                print(f"[{'OK' if ok else 'NO_MATCH'}] {url} (HTTP {resp.status}, contains={ok})")
                all_ok = all_ok and ok
            except Exception as exc:
                print(f"[ERROR] {url} ({exc})")
                all_ok = False
    return 0 if all_ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="x-trend-to-aichili",
        description="Discover AI video trends on X and quote $0 dry-run render plans via AI Chili.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Search X trends and build AI Chili $0 dry-run video plans.")
    scan.add_argument("--query", default=DEFAULT_QUERY, help="X advanced_search query.")
    scan.add_argument("--since-days", type=int, default=7, help="Append UTC since:YYYY-MM-DD filter (0 disables; avoids stale all-time Top results).")
    scan.add_argument("--query-type", default="Top", choices=["Top", "Latest"], help="Search ordering.")
    scan.add_argument("--top", type=int, default=3, help="Number of ranked signals to return.")
    scan.add_argument("--plan", action="store_true", help="Call POST /api/v1/generations/plan ($0 cost) when AICHILI_API_KEY is set.")
    scan.add_argument("--execute", action="store_true", help="Opt-in: submit the #1 ranked brief to POST /api/v1/generations (spends credits).")
    scan.add_argument("--json", action="store_true", help="Emit JSON output.")
    scan.set_defaults(func=cmd_scan)

    acct = sub.add_parser("account", help="Inspect an X profile via GET /twitter/user/info.")
    acct.add_argument("username", help="X handle (with or without @).")
    acct.set_defaults(func=cmd_account)

    verify = sub.add_parser("verify-post", help="Verify public URLs or X posts still contain an expected string/referral code.")
    verify.add_argument("--contains", required=True, help="Substring or share code to verify.")
    verify.add_argument("urls", nargs="+", help="One or more public post URLs.")
    verify.set_defaults(func=cmd_verify_post)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
