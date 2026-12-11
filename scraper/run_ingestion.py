import os
import django
import sys
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)
sys.path.append(os.path.join(BASE_DIR, 'scraper', 'fotmob'))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from api.models import Team, Match
from scraper.fotmob.scraper import FotMobScraper
from scraper.fotmob.utils.scraper_helpers import parse_match_date

def clean_stat(val):
    """Normalize statistical string inputs to floating-point representation."""
    if isinstance(val, str):
        val = val.replace('%', '')
    try:
        return float(val)
    except:
        return 0.0

def run():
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
                    
                    # Extract numeric score from string representations
                    score_raw = str(home_row.get('Score') or home_row.get('score', '0-0'))
                    parts = re.findall(r'\d+', score_raw)
                    h_score = int(parts[0]) if len(parts) >= 1 else 0
                    a_score = int(parts[1]) if len(parts) >= 2 else 0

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
                        'home_xg': clean_stat(home_row.get('Expected goals (xG)', 0)),
                        'away_xg': clean_stat(away_row.get('Expected goals (xG)', 0)),
                        'home_possession': clean_stat(home_row.get('Ball possession', 50)),
                        'away_possession': clean_stat(away_row.get('Ball possession', 50)),
                        'home_shots': int(clean_stat(home_row.get('Total shots', 0))),
                        'away_shots': int(clean_stat(away_row.get('Total shots', 0))),
                        'home_shots_on_target': int(clean_stat(home_row.get('Shots on target', 0))),
                        'away_shots_on_target': int(clean_stat(away_row.get('Shots on target', 0))),
                        'status': home_row.get('Status') or home_row.get('status', 'FT')
                    }
                    # Keep the stored date when the scrape has none
                    if match_date is not None:
                        defaults['date'] = match_date

                    match_obj, created = Match.objects.update_or_create(fotmob_id=match_id, defaults=defaults)
                    print(f"[{'Created' if created else 'Updated'}] {h_name} {h_score}-{a_score} {a_name}")

                except Exception as e:
                    print(f"Error processing match at index {i}: {e}")

    except Exception as e:
        print(f"General error: {e}")
    finally:
        print("Closing scraper...")
        bot.close()

if __name__ == "__main__":
    run()