# api/ml/predictor.py
import joblib
import pandas as pd
import os
from django.conf import settings
from api.models import Match, Team

class FootballPredictor:
    def __init__(self):
        # Încărcăm modelul doar o dată, la inițializare
        model_path = os.path.join(settings.BASE_DIR, 'api', 'ml', 'football_model_final.pkl')
        try:
            self.model = joblib.load(model_path)
            print("✅ ML Model loaded successfully.")
        except Exception as e:
            print(f"❌ Error loading ML model: {e}")
            self.model = None

        # Lista de Tiers (hardcodată pentru viteză sau preluată din DB)
        self.team_tiers = self._get_tier_mapping()

    def _get_tier_mapping(self):
        # Aici punem logica ta de Tier List
        current_standings = [
            "Arsenal", "Manchester City", "Aston Villa", "Manchester United", # Tier 1
            "Chelsea", "Liverpool", "Brentford", # Tier 2
            "Everton", "Bournemouth", "Newcastle United", "Sunderland", "Fulham", "Crystal Palace", "Brighton & Hove Albion", # Tier 3
            "Leeds United", "Tottenham Hotspur", "Nottingham Forest", "West Ham United", "Burnley", "Wolverhampton Wanderers" # Tier 4
        ]
        tier_map = {}
        for rank, name in enumerate(current_standings):
            pos = rank + 1
            if pos <= 4: tier = 1
            elif pos <= 7: tier = 2
            elif pos <= 14: tier = 3
            else: tier = 4
            tier_map[name] = tier
        return tier_map

    def get_tier(self, team_name):
        for key, tier in self.team_tiers.items():
            if key in team_name or team_name in key:
                return tier
        return 3 # Default Tier

    def get_recent_stats(self, team_id, match_date):
        """
        Calculează media pe ultimele 5 meciuri ANTERIOARE datei meciului.
        """
        # Luăm ultimele 10 meciuri ca să avem de unde alege 5 terminate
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
        
        matches = matches.order_by('-date')[:10] # Luăm un buffer
        
        # Procesăm statisticile
        stats = []
        for m in matches:
            is_home = (m.home_team_id == team_id)
            
            goals = m.home_score if is_home else m.away_score
            opp_goals = m.away_score if is_home else m.home_score
            
            # Puncte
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
            return None # Nu avem destule date
            
        # Calculăm media pe primele 5 (cele mai recente)
        return df.head(5).mean()

    def predict(self, home_team_obj, away_team_obj, match_date):
        if not self.model:
            return None

        # 1. Calculăm Tiers
        t_h = self.get_tier(home_team_obj.name)
        t_a = self.get_tier(away_team_obj.name)

        # 2. Calculăm Rolling Stats
        stats_h = self.get_recent_stats(home_team_obj.id, match_date)
        stats_a = self.get_recent_stats(away_team_obj.id, match_date)

        if stats_h is None or stats_a is None:
            return {"error": "Insufficient data"}

        # 3. Construim Input DataFrame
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

        # 4. Predicție
        probs = self.model.predict_proba(input_data)[0]
        prediction = self.model.predict(input_data)[0]
        
        return {
            "prediction": int(prediction), # 0, 1 sau 2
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