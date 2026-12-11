
"""Helper functions for scraper logic."""

from datetime import datetime, timezone

DATE_FORMATS_WITH_YEAR = ["%A, %B %d, %Y", "%a, %b %d, %Y", "%A, %d %B %Y", "%a, %d %b %Y", "%B %d, %Y", "%d %B %Y"]
DATE_FORMATS_NO_YEAR = ["%A, %B %d", "%a, %b %d", "%A, %d %B", "%a, %d %b", "%B %d", "%d %B"]


def parse_match_date(date_str, season):
    """
    Parse a FotMob date header into a timezone-aware (UTC) datetime.

    Args:
        date_str (str): Header text like "Saturday, August 16, 2025" or "Sat, Aug 16"
        season (str): Season in format "YYYY-YYYY", used when the header has no year

    Returns:
        datetime or None: Aware datetime at midnight UTC, or None if unparseable
    """
    if not date_str or not isinstance(date_str, str):
        return None
    text = date_str.strip()

    for fmt in DATE_FORMATS_WITH_YEAR:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    try:
        start_year, end_year = (int(y) for y in season.split('-'))
    except (AttributeError, ValueError):
        return None

    for fmt in DATE_FORMATS_NO_YEAR:
        try:
            # Prefix the year so Feb 29 parses
            parsed = datetime.strptime(f"2000 {text}", f"%Y {fmt}")
        except ValueError:
            continue
        # Seasons run Aug-May: July onwards belongs to the first year
        year = start_year if parsed.month >= 7 else end_year
        try:
            return parsed.replace(year=year, tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def calculate_match_points(home_goals, away_goals):
    """
    Calculate points for home and away teams based on goals.
    
    Args:
        home_goals (int): Goals scored by home team
        away_goals (int): Goals scored by away team
        
    Returns:
        tuple: (home_points, away_points)
    """
    if home_goals > away_goals:
        return 3, 0
    elif away_goals > home_goals:
        return 0, 3
    else:
        return 1, 1


def parse_score(score_str):
    """
    Parse score string to extract goals.
    
    Args:
        score_str (str): Score string like "2 - 1"
        
    Returns:
        tuple: (home_goals, away_goals) or (0, 0) if parsing fails
    """
    if score_str and ' - ' in score_str:
        try:
            parts = score_str.split(' - ')
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                return int(parts[0]), int(parts[1])
        except:
            pass
    return 0, 0


def create_team_rows(match, round_num):
    """
    Create home and away team rows from a match dictionary.
    
    Args:
        match (dict): Match data dictionary
        round_num (int): Round number
        
    Returns:
        tuple: (home_row, away_row)
    """
    # Common match info
    base_info = {
        "Date": match['date'],
        "Round": round_num,
        "Match": f"{match['home']} - {match['away']}",
        "Score": match['score'],
        "Status": match['status'],
        "Url": match['url']
    }
    
    # Parse score to calculate goals and points
    home_goals, away_goals = parse_score(match['score'])
    home_points, away_points = calculate_match_points(home_goals, away_goals)
    
    # Create home row
    home_row = base_info.copy()
    home_row["Team"] = match['home']
    home_row["Side"] = "Home"
    home_row["Opponent"] = match['away']
    home_row["Goal scored"] = home_goals
    home_row["Goal conceded"] = away_goals
    home_row["points"] = home_points
    
    # Create away row
    away_row = base_info.copy()
    away_row["Team"] = match['away']
    away_row["Side"] = "Away"
    away_row["Opponent"] = match['home']
    away_row["Goal scored"] = away_goals
    away_row["Goal conceded"] = home_goals
    away_row["points"] = away_points
    
    return home_row, away_row
