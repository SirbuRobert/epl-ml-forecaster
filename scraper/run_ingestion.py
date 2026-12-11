import os
import django
import sys
import re
import logging

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)
sys.path.append(os.path.join(BASE_DIR, 'scraper', 'fotmob'))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from api.models import Team, Match
from scraper.fotmob.scraper import FotMobScraper
from scraper.fotmob.utils.scraper_helpers import parse_match_date

logger = logging.getLogger(__name__)


def clean_stat(val):
    """Normalize statistical string inputs to float; None when missing or unparseable."""
    if val is None:
        return None
    if isinstance(val, str):
        val = val.replace('%', '').strip()
    try:
        return float(val)
    except (TypeError, ValueError):
        logger.warning("Unparseable stat value %r", val)
        return None


def clean_int_stat(val):
    num = clean_stat(val)
    return None if num is None else int(num)


def parse_score(score_raw, status):
    """Return (home, away) goals only for finished matches; kick-off times like '15:00' are not scores."""
    if status != 'FT' or not score_raw:
        return None, None
    parts = re.findall(r'\d+', str(score_raw))
    if len(parts) < 2:
        return None, None
    return int(parts[0]), int(parts[1])

def run():
    logging.basicConfig(level=logging.INFO)
    season = "2025-2026"
    bot = FotMobScraper()
    
    try:
        # Iterate over all fixtures in the season (38 rounds)
        for round_num in range(1, 39):
            print(f"\n🚀 Initiating data pipeline: {season}, Round {round_num}")
            
            results = bot.get_matches_with_stats(season, round_num)
            
            if not results:
                print(f"Skipping round {round_num} - no data.")
                continue

            print(f"Extracted {len(results)} rows. Processing round {round_num}...")

            for i in range(0, len(results), 2):
                try:
                    home_row = results[i]
                    away_row = results[i+1]
                    
                    h_name = home_row.get('Team') or home_row.get('home')
                    a_name = away_row.get('Team') or away_row.get('away')
                    
                    status = home_row.get('Status') or home_row.get('status')
                    h_score, a_score = parse_score(home_row.get('Score') or home_row.get('score'), status)

                    # Parse unique match identifier from FotMob URL
                    m_url = home_row.get('url') or home_row.get('Url')
                    match_id = int(m_url.split('#')[-1]) if '#' in m_url else int(m_url.split('/')[-2])

                    match_date = parse_match_date(home_row.get('Date'), season)
                    if match_date is None and not Match.objects.filter(fotmob_id=match_id).exists():
                        print(f"Skipping {h_name} vs {a_name}: unparseable date {home_row.get('Date')!r}")
                        continue

                    defaults = {
                        'home_team': Team.objects.get_or_create(name=h_name)[0],
                        'away_team': Team.objects.get_or_create(name=a_name)[0],
                        'home_score': h_score,
                        'away_score': a_score,
                        'home_xg': clean_stat(home_row.get('Expected goals (xG)')),
                        'away_xg': clean_stat(away_row.get('Expected goals (xG)')),
                        'home_possession': clean_stat(home_row.get('Ball possession')),
                        'away_possession': clean_stat(away_row.get('Ball possession')),
                        'home_shots': clean_int_stat(home_row.get('Total shots')),
                        'away_shots': clean_int_stat(away_row.get('Total shots')),
                        'home_shots_on_target': clean_int_stat(home_row.get('Shots on target')),
                        'away_shots_on_target': clean_int_stat(away_row.get('Shots on target')),
                        'status': status
                    }
                    # Keep the stored date when the scrape has none
                    if match_date is not None:
                        defaults['date'] = match_date

                    match_obj, created = Match.objects.update_or_create(fotmob_id=match_id, defaults=defaults)
                    if status == 'FT' and match_obj.home_xg is None:
                        logger.warning("Missing stats for finished match %s vs %s (%s)", h_name, a_name, m_url)
                    print(f"[{'Created' if created else 'Updated'}] {h_name} {h_score}-{a_score} {a_name}")

                except Exception:
                    logger.exception("Error processing match at index %s", i)

    except Exception as e:
        print(f"General error: {e}")
    finally:
        print("Closing scraper...")
        bot.close()

if __name__ == "__main__":
    run()