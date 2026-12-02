"""Signal filtering, engagement-velocity scoring, and AI Chili model routing."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

NOISE_PATTERNS = (
    re.compile(r"\b(airdrop|giveaway|whitelist|follow\s*&\s*rt|retweet\s+to\s+win)\b", re.I),
    re.compile(r"\b(dm\s+me|link\s+in\s+bio\s+for\s+free\s+crypto)\b", re.I),
)


@dataclass(frozen=True)
class RankedSignal:
    tweet_id: str
    author: str
    author_followers: int
    url: str
    text: str
    likes: int
    replies: int
    retweets: int
    views: int
    engagement_score: float
    engagement_rate_pct: float
    recommended_model: str
    recommended_ratio: str
    recommended_resolution: str
    recommended_duration_s: int
    creative_brief: str


def is_noise_tweet(tweet: dict[str, Any]) -> bool:
    text = str(tweet.get("text") or "").strip()
    if len(text) < 28 or text.startswith("RT @"):
        return True
    return any(pat.search(text) for pat in NOISE_PATTERNS)


def choose_aichili_route(text: str) -> tuple[str, str, str, int, str]:
    """Route a social trend to the best-fit AI Chili model and safe-zone geometry."""
    low = text.lower()
    if any(k in low for k in ("avatar", "lip-sync", "lipsync", "presenter", "talking head", "spokesperson")):
        return (
            "avatar-talk",
            "9:16",
            "768p",
            15,
            "Studio talking-presenter explainer responding to trending AI video discussion, crisp rim lighting, steady medium close-up, broadcast audio clarity.",
        )
    if any(k in low for k in ("short drama", "micro-drama", "microdrama", "episode", "cliffhanger", "series", "wuxia")):
        return (
            "wan3.0-video",
            "9:16",
            "1080p",
            15,
            "Continuous 15-second vertical 9:16 cinematic short-drama tracking shot through a rain-lit neon corridor, dramatic dolly-in, high-contrast film look.",
        )
    if any(k in low for k in ("dance", "choreography", "action", "camera move", "fight", "motion")):
        return (
            "seedance-2.5",
            "16:9",
            "1080p",
            5,
            "Dynamic 16:9 tracking camera sweeping around an athletic silhouette under dramatic volumetric spotlights, crisp motion cadence, cinema lens flare.",
        )
    return (
        "h3-vdn",
        "16:9",
        "2k",
        5,
        "Wide 2K cinema showcase shot of an atmospheric neon studio stage with crisp rain reflections, slow push-in dolly, natural stereo soundscape, 24fps film grain.",
    )


def score_and_rank(tweets: list[dict[str, Any]], top_n: int = 5) -> list[RankedSignal]:
    ranked: list[RankedSignal] = []
    seen_ids: set[str] = set()
    for tw in tweets:
        tid = str(tw.get("id") or "")
        if not tid or tid in seen_ids or is_noise_tweet(tw):
            continue
        seen_ids.add(tid)

        author_obj = tw.get("author") or {}
        author = str(author_obj.get("userName") or tw.get("userName") or "unknown")
        followers = int(author_obj.get("followers") or 0)
        likes = int(tw.get("likeCount") or 0)
        replies = int(tw.get("replyCount") or 0)
        retweets = int(tw.get("retweetCount") or 0)
        views = int(tw.get("viewCount") or 0)
        text = " ".join(str(tw.get("text") or "").split())

        weighted = likes + (3.0 * replies) + (2.0 * retweets)
        rate_pct = round((likes / views) * 100.0, 3) if views > 0 else 0.0
        # Reward discussion density (replies) and organic rate over raw vanity impressions.
        score = round(weighted * (1.0 + min(rate_pct, 5.0) / 10.0), 2)

        model_id, ratio, resolution, duration_s, brief = choose_aichili_route(text)
        url = str(tw.get("url") or f"https://x.com/{author}/status/{tid}")
        ranked.append(
            RankedSignal(
                tweet_id=tid,
                author=author,
                author_followers=followers,
                url=url,
                text=text,
                likes=likes,
                replies=replies,
                retweets=retweets,
                views=views,
                engagement_score=score,
                engagement_rate_pct=rate_pct,
                recommended_model=model_id,
                recommended_ratio=ratio,
                recommended_resolution=resolution,
                recommended_duration_s=duration_s,
                creative_brief=brief,
            )
        )

    ranked.sort(key=lambda item: item.engagement_score, reverse=True)
    return ranked[: max(1, int(top_n))]
