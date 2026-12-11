from datetime import datetime, timezone

from django.test import SimpleTestCase, TestCase

from api.models import Team
from scraper.fotmob.utils.scraper_helpers import parse_match_date
from scraper.run_ingestion import clean_stat, parse_score


class ParseMatchDateTests(SimpleTestCase):
    def test_parses_header_with_year_as_aware_utc(self):
        # Given a FotMob date header that includes the year
        header = "Saturday, August 16, 2025"

        # When it is parsed
        parsed = parse_match_date(header, "2025-2026")

        # Then it is the real match day, timezone-aware
        self.assertEqual(parsed, datetime(2025, 8, 16, tzinfo=timezone.utc))
        self.assertIsNotNone(parsed.tzinfo)

    def test_infers_year_from_season_when_missing(self):
        # Given headers without a year on both sides of the new year
        autumn, spring = "Sat, Aug 16", "Sunday, May 24"

        # When they are parsed for the 2025-2026 season
        parsed_autumn = parse_match_date(autumn, "2025-2026")
        parsed_spring = parse_match_date(spring, "2025-2026")

        # Then each gets the year of its half of the season
        self.assertEqual(parsed_autumn, datetime(2025, 8, 16, tzinfo=timezone.utc))
        self.assertEqual(parsed_spring, datetime(2026, 5, 24, tzinfo=timezone.utc))

    def test_returns_none_for_unparseable_input(self):
        # Given values that are not dates
        values = [None, "", "N/A", "15:00"]

        # When they are parsed
        results = [parse_match_date(v, "2025-2026") for v in values]

        # Then none of them yields a date
        self.assertEqual(results, [None, None, None, None])


class CleanStatTests(SimpleTestCase):
    def test_missing_or_broken_stats_are_null(self):
        # Given stat values from a failed or partial scrape
        values = [None, "", "N/A"]

        # When they are cleaned
        results = [clean_stat(v) for v in values]

        # Then they are stored as NULL rather than fake zeros
        self.assertEqual(results, [None, None, None])

    def test_percentages_are_parsed(self):
        # Given a possession value with a percent sign
        value = "54%"

        # When it is cleaned
        result = clean_stat(value)

        # Then the number is kept
        self.assertEqual(result, 54.0)


class ParseScoreTests(SimpleTestCase):
    def test_kickoff_time_is_not_a_score(self):
        # Given an upcoming fixture whose score field holds the kick-off time
        score_raw, status = "15:00", "Upcoming"

        # When the score is parsed
        result = parse_score(score_raw, status)

        # Then no score is recorded
        self.assertEqual(result, (None, None))

    def test_finished_match_score_is_parsed(self):
        # Given a finished match
        score_raw, status = "2 - 1", "FT"

        # When the score is parsed
        result = parse_score(score_raw, status)

        # Then both goals are recorded
        self.assertEqual(result, (2, 1))


class PredictEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ["Arsenal", "Manchester United", "Newcastle United"]:
            Team.objects.create(name=name)

    def test_ambiguous_team_name_returns_400(self):
        # Given a partial name that matches two teams

        # When a prediction is requested with it
        response = self.client.get("/api/predict/United/Arsenal/")

        # Then the request is rejected as ambiguous
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "Ambiguous team name")

    def test_same_team_on_both_sides_returns_400(self):
        # Given the same team as home and away

        # When a prediction is requested
        response = self.client.get("/api/predict/Arsenal/Arsenal/")

        # Then the request is rejected
        self.assertEqual(response.status_code, 400)

    def test_unknown_team_returns_404(self):
        # Given a name that matches no team

        # When a prediction is requested with it
        response = self.client.get("/api/predict/Barcelona/Arsenal/")

        # Then the team is reported as not found
        self.assertEqual(response.status_code, 404)

    def test_insufficient_history_returns_422(self):
        # Given two valid teams with no finished matches in the database

        # When a prediction is requested by exact name
        response = self.client.get("/api/predict/Arsenal/Manchester United/")

        # Then the API reports unprocessable input instead of a 200 with an error body
        self.assertEqual(response.status_code, 422)
        self.assertIn("Insufficient", response.json()["error"])
