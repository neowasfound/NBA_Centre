import os
import unittest
from unittest.mock import Mock, patch

import requests

from app.nba_api import get_api_response, get_retry_delay, get_season_games


def response(status, headers=None, data=None):
    result = Mock(status_code=status, headers=headers or {})
    if status >= 400:
        result.raise_for_status.side_effect = requests.HTTPError(response=result)
    result.json.return_value = data or {}
    return result


@patch.dict(os.environ, {"BALLDONTLIE_API_KEY": "test"})
class ApiTests(unittest.TestCase):
    @patch("app.nba_api.time.sleep")
    @patch("app.nba_api.requests.get")
    def test_permanent_error_is_not_retried(self, get, sleep):
        get.return_value = response(401)
        with self.assertRaises(requests.HTTPError):
            get_api_response("/teams")
        get.assert_called_once()
        sleep.assert_not_called()

    @patch("app.nba_api.time.sleep")
    @patch("app.nba_api.requests.get")
    def test_transient_errors_are_retried(self, get, sleep):
        success = response(200)
        get.side_effect = [requests.Timeout(), response(503), success]
        self.assertIs(get_api_response("/teams"), success)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch("app.nba_api.time.sleep")
    @patch("app.nba_api.requests.get")
    def test_long_rate_limit_is_returned_without_blocking(self, get, sleep):
        get.return_value = response(429, {"Retry-After": "120"})
        with self.assertRaises(requests.HTTPError):
            get_api_response("/teams")
        get.assert_called_once()
        sleep.assert_not_called()
        self.assertEqual(get_retry_delay(response(429, {"Retry-After": "nan"})), 12)

    @patch("app.nba_api.time.sleep")
    @patch("app.nba_api.get_api_response")
    def test_season_games_paginates_and_filters(self, get, _sleep):
        get_season_games.cache_clear()
        self.addCleanup(get_season_games.cache_clear)
        get.side_effect = [
            response(200, data={"data": [{"id": 1, "status_state": "final", "date": "2020-01-01"}],
                                "meta": {"next_cursor": 42}}),
            response(200, data={"data": [{"id": 2, "status_state": "scheduled"}], "meta": {}}),
        ]
        self.assertEqual([game["id"] for game in get_season_games(2019)], [1])
        self.assertEqual(get.call_args.kwargs["params"]["cursor"], 42)
