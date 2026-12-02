"""Unit tests for x-trend-to-aichili (no live network calls)."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from x_trend_to_aichili.aichili import AIChiliClient, build_cli_command
from x_trend_to_aichili.cli import apply_since_window
from x_trend_to_aichili.ranking import choose_aichili_route, is_noise_tweet, score_and_rank
from x_trend_to_aichili.twitterapi import estimate_read_cost, expand_tweet_text, extract_status_id


class TestTwitterAPIHelpers(unittest.TestCase):
    def test_cost_comparison_math(self) -> None:
        c = estimate_read_cost(1000)
        self.assertAlmostEqual(c.twitterapi_usd, 0.15)
        self.assertAlmostEqual(c.official_x_usd, 5.00)
        self.assertAlmostEqual(c.savings_usd, 4.85)
        self.assertAlmostEqual(c.savings_multiple, 33.3)

    def test_tco_expansion_includes_expanded_url(self) -> None:
        tw = {
            "text": "Check out this pipeline https://t.co/abc123",
            "entities": {
                "urls": [
                    {"url": "https://t.co/abc123", "expanded_url": "https://twitterapi.io/?ref=kel8vy39"}
                ]
            },
        }
        expanded = expand_tweet_text(tw)
        self.assertIn("https://twitterapi.io/?ref=kel8vy39", expanded)

    def test_extract_status_id(self) -> None:
        self.assertEqual(extract_status_id("https://x.com/aichilivideo/status/1900000000000000001"), "1900000000000000001")
        self.assertEqual(extract_status_id("1900000000000000001"), "1900000000000000001")
        self.assertIsNone(extract_status_id("https://dev.to/aichiliai/some-post"))


class TestRankingAndRouting(unittest.TestCase):
    def test_noise_filter_drops_retweets_and_giveaways(self) -> None:
        self.assertTrue(is_noise_tweet({"text": "RT @someone: cool AI video"}))
        self.assertTrue(is_noise_tweet({"text": "Massive crypto airdrop giveaway! Retweet to win!"}))
        self.assertFalse(is_noise_tweet({"text": "Testing multi-shot character consistency in AI short dramas today."}))

    def test_model_routing_selects_expected_models(self) -> None:
        self.assertEqual(choose_aichili_route("New lip-sync talking head avatar workflow")[0], "avatar-talk")
        self.assertEqual(choose_aichili_route("Serialized vertical AI short drama cliffhanger")[0], "wan3.0-video")
        self.assertEqual(choose_aichili_route("Fast action choreography camera move")[0], "seedance-2.5")
        self.assertEqual(choose_aichili_route("2K cinema lighting comparison across models")[0], "h3-vdn")

    def test_score_and_rank_orders_by_engagement_velocity(self) -> None:
        tweets = [
            {
                "id": "1",
                "text": "Low engagement post about AI video generation tooling",
                "likeCount": 10,
                "replyCount": 1,
                "retweetCount": 0,
                "viewCount": 5000,
                "author": {"userName": "low", "followers": 100},
            },
            {
                "id": "2",
                "text": "Deep breakdown of AI short drama rendering pipelines and multi-shot pacing",
                "likeCount": 420,
                "replyCount": 45,
                "retweetCount": 38,
                "viewCount": 60000,
                "author": {"userName": "high", "followers": 18000},
            },
        ]
        ranked = score_and_rank(tweets, top_n=2)
        self.assertEqual(len(ranked), 2)
        self.assertEqual(ranked[0].author, "high")
        self.assertEqual(ranked[0].recommended_model, "wan3.0-video")


class TestAIChiliClient(unittest.TestCase):
    def test_plan_generation_uses_zero_cost_plan_endpoint(self) -> None:
        client = AIChiliClient(api_key="chili_sk_test_dummy")
        fake_response = {
            "segments": 1,
            "total_duration_s": 5,
            "total_credits": 13,
            "segment_durations": [5],
            "upscale_credits": 0,
            "estimated": False,
        }
        with patch.object(client, "_request", return_value=(fake_response, 480.0)) as mock_req:
            plan = client.plan_generation(
                model_id="h3-vdn",
                prompt="Wide neon cinema shot",
                duration_s=5,
                resolution="2k",
                ratio="16:9",
            )
            mock_req.assert_called_once()
            method, path, body = mock_req.call_args[0]
            self.assertEqual(method, "POST")
            self.assertEqual(path, "/generations/plan")
            self.assertEqual(body["model_id"], "h3-vdn")
            self.assertEqual(plan.total_credits, 13)
            self.assertIn("npx -y aichili generate", plan.cli_command)

    def test_build_cli_command_quotes_prompt(self) -> None:
        cmd = build_cli_command("h3-vdn", "Neon rain & mist", duration_s=5, resolution="2k", ratio="16:9")
        self.assertIn("--model h3-vdn", cmd)
        self.assertIn("--resolution 2k", cmd)

    def test_apply_since_window_appends_utc_date_once(self) -> None:
        q = apply_since_window('"AI video" lang:en', 7)
        self.assertIn("since:", q)
        self.assertEqual(apply_since_window('"AI video" since:2026-11-01', 7), '"AI video" since:2026-11-01')
        self.assertEqual(apply_since_window('"AI video"', 0), '"AI video"')


if __name__ == "__main__":
    unittest.main()
