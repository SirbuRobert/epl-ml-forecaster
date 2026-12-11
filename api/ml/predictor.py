# api/ml/predictor.py
import joblib
import pandas as pd
import os
from django.conf import settings
from api.models import Match, Team


class InsufficientDataError(Exception):
    """Not enough finished matches to build the rolling features."""


class FootballPredictor:
    def __init__(self):
        """Initialize the predictor by loading the robust serialized AI model."""
        model_path = os.path.join(settings.BASE_DIR, 'api', 'ml', 'football_model_final.pkl')
        try:
            self.model = joblib.load(model_path)
            print("✅ ML Model loaded successfully.")
        except Exception as e:
            print(f"❌ Error loading ML model: {e}")
            self.model = None

    @staticmethod
    def season_start(match_date):
        """Return the 1 July that opens the season containing match_date."""
        year = match_date.year if match_date.month >= 7 else match_date.year - 1
        return match_date.replace(year=year, month=7, day=1, hour=0, minute=0, second=0, microsecond=0)

    @staticmethod
    def tier_for_position(pos):
        if pos <= 4: return 1
        if pos <= 7: return 2
        if pos <= 14: return 3
        return 4

    def get_tiers(self, match_date):
        """
        Map team_id -> tier from the league table as it stood before match_date
        (current season so far, or last season's final table before the first match).
        """
        start = self.season_start(match_date)
        matches = Match.objects.filter(status='FT', date__gte=start, date__lt=match_date)
        if not matches.exists():
            prev_start = start.replace(year=start.year - 1)
            matches = Match.objects.filter(status='FT', date__gte=prev_start, date__lt=start)

        table = {}
        for m in matches.only('home_team_id', 'away_team_id', 'home_score', 'away_score'):
            for team_id, gf, ga in ((m.home_team_id, m.home_score, m.away_score),
                                    (m.away_team_id, m.away_score, m.home_score)):
                row = table.setdefault(team_id, [0, 0, 0])  # points, goal difference, goals for
                row[0] += 3 if gf > ga else (1 if gf == ga else 0)
                row[1] += gf - ga
                row[2] += gf

        ranking = sorted(table, key=lambda t: table[t], reverse=True)
        return {team_id: self.tier_for_position(pos) for pos, team_id in enumerate(ranking, start=1)}

    def get_tier(self, tiers, team_id):
        """Tier from the point-in-time table; teams absent from it (e.g. promoted) are mid-table."""
        return tiers.get(team_id, 3)

    def get_recent_stats(self, team_id, match_date):
        """
        Calculates the rolling average statistics for the last 5 matches 
        prior to the specified match date.
        """
        # Fetch an extended buffer of matches to guarantee 5 completed fixtures
        matches = Match.objects.filter(
            date__lt=match_date,
            status='FT'
        ).filter(
            home_team_id=team_id
        ) | Match.objects.filter(
            date__lt=match_date,
            status='FT'
        ).filter(
            away_team_id=team_id
        )
        
        matches = matches.order_by('-date')[:10]
        
        # Aggregate match statistics
        stats = []
        for m in matches:
            is_home = (m.home_team_id == team_id)
            
            goals = m.home_score if is_home else m.away_score
            opp_goals = m.away_score if is_home else m.home_score
            
            # Assign points for match outcome
            if goals > opp_goals: pts = 3
            elif goals == opp_goals: pts = 1
            else: pts = 0
            
            row = {
                'goals': goals,
                'xg': m.home_xg if is_home else m.away_xg,
                'shots': m.home_shots if is_home else m.away_shots,
                'possession': m.home_possession if is_home else m.away_possession,
                'points': pts
            }
            stats.append(row)
            
        df = pd.DataFrame(stats)
        
        if len(df) < 3:
            return None  # Insufficient historical data
            
        # Compute mean over the 5 most recent matches
        return df.head(5).mean()

    def predict(self, home_team_obj, away_team_obj, match_date):
        """
        Execute prediction inference for a given fixture.
        Returns match outcome probabilities and projected winner.
        """
        if not self.model:
            return None

        # 1. Evaluate Team Strength Tiers as of the match date
        tiers = self.get_tiers(match_date)
        t_h = self.get_tier(tiers, home_team_obj.id)
        t_a = self.get_tier(tiers, away_team_obj.id)

        # 2. Compute Rolling Form Statistics
        stats_h = self.get_recent_stats(home_team_obj.id, match_date)
        stats_a = self.get_recent_stats(away_team_obj.id, match_date)

        if stats_h is None or stats_a is None:
            raise InsufficientDataError("Insufficient historical data for feature extraction")

        # 3. Construct Feature Vector DataFrame
        input_data = pd.DataFrame({
            'tier_h': [t_h],
            'tier_a': [t_a],
            'diff_tier': [t_h - t_a],
            
            'rolling_points_h': [stats_h['points']],
            'rolling_points_a': [stats_a['points']],
            'diff_points': [stats_h['points'] - stats_a['points']],
            
            'rolling_xg_h': [stats_h['xg']],
            'rolling_xg_a': [stats_a['xg']],
            'diff_xg': [stats_h['xg'] - stats_a['xg']],
            
            'rolling_goals_h': [stats_h['goals']],
            'rolling_goals_a': [stats_a['goals']]
        })

        # 4. Generate Machine Learning Predictions
        probs = self.model.predict_proba(input_data)[0]
        prediction = self.model.predict(input_data)[0]
        
        return {
            "prediction": int(prediction),  # Encode result map (0=Draw, 1=Home, 2=Away)
            "probabilities": {
                "home": round(probs[1] * 100, 1),
                "draw": round(probs[0] * 100, 1),
                "away": round(probs[2] * 100, 1)
            },
            "context": {
                "tier_h": t_h,
                "tier_a": t_a,
                "form_h": round(stats_h['points'], 2),
                "form_a": round(stats_a['points'], 2)
            }
        }