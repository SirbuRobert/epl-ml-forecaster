from datetime import datetime, timezone

from django.test import SimpleTestCase

from scraper.fotmob.utils.scraper_helpers import parse_match_date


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
