import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from x_trend_to_aichili.twitterapi import BLIPBIRD_BASE, TwitterAPIClient


def reply(**payload):
    return io.BytesIO(json.dumps(payload).encode())


@patch.dict(os.environ, {"BLIPBIRD_API_KEY": " new ", "TWITTERAPI_IO_KEY": "old"})
class ReaderTest(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_scan_profile_and_verification(self, get):
        get.side_effect = [
            reply(tweets=[{"id": "1"}], has_next_page=True, next_cursor="second"),
            reply(data={"userName": "demo"}),
            reply(tweets=[{"id": "1"}]),
        ]
        reader = TwitterAPIClient.from_env()
        result = reader.advanced_search("test", cursor="a+b")
        self.assertEqual(result.next_cursor, "second")
        self.assertAlmostEqual(result.cost.twitterapi_usd, 0.0003)
        self.assertEqual(reader.get_user_info("@demo")[0]["userName"], "demo")
        self.assertEqual(reader.get_tweets_by_ids(["1"])[0], [{"id": "1"}])
        first = get.call_args_list[0].args[0]
        self.assertEqual(parse_qs(urlparse(first.full_url).query)["cursor"], ["a+b"])
        for call in get.call_args_list:
            req = call.args[0]
            self.assertEqual(req.host, "api.blipbird.com")
            self.assertEqual(req.get_header("X-api-key"), "new")
            self.assertNotIn("X-api-key", req.headers)

    def test_legacy_and_custom_clients_do_not_inherit_new_key(self):
        self.assertEqual(TwitterAPIClient().api_key, "old")
        self.assertEqual(TwitterAPIClient("provided", "https://example.org").api_key, "provided")
        with self.assertRaises(ValueError):
            TwitterAPIClient(base_url=BLIPBIRD_BASE)
        os.environ["BLIPBIRD_API_KEY"] = " "
        self.assertEqual(TwitterAPIClient.from_env().api_key, "old")

    @patch("urllib.request.urlopen")
    def test_empty_results_and_failed_search_are_distinct(self, get):
        get.side_effect = [reply(tweets=[]), reply(status="error", tweets=[])]
        reader = TwitterAPIClient.from_env()
        cost = reader.advanced_search("empty").cost
        self.assertEqual(cost.tweet_count, 0)
        self.assertAlmostEqual(cost.twitterapi_usd, 0.00030)
        self.assertAlmostEqual(cost.savings_usd, -0.00030)
        self.assertEqual(cost.savings_multiple, 0)
        with self.assertRaisesRegex(RuntimeError, "Blipbird"):
            reader.advanced_search("failed")
