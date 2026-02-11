from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Team, Match
from .ml.predictor import FootballPredictor
from django.utils import timezone
from django.db.models import Q
from django.shortcuts import render

# --- 1. Initialize AI (Once) ---
predictor = FootballPredictor()

@api_view(['GET'])
def get_teams(request):
    """ Returns list of all teams """
    teams = Team.objects.all().values('id', 'name')
    return Response(list(teams))

@api_view(['GET'])
def get_matches(request):
    """ Returns last 50 finished matches """
    matches = Match.objects.filter(status='FT').order_by('-date')[:50]
    
    # Build response manually (no complex Serializer for now)
    data = []
    for m in matches:
        # Find team names (optimizable, but ok for start)
        try:
            h_name = Team.objects.get(id=m.home_team_id).name
            a_name = Team.objects.get(id=m.away_team_id).name
        except:
            h_name = "Unknown"
            a_name = "Unknown"
            
        data.append({
            "date": m.date,
            "home_team": h_name,
            "away_team": a_name,
            "score": f"{m.home_score} - {m.away_score}"
        })
    return Response(data)

# --- 3. New Function (AI Prediction API) ---

@api_view(['GET'])
def predict_match(request, home_team, away_team):
    """
    Example URL: /api/predict/Arsenal/Brentford
    """
    # Find teams
    h_team = Team.objects.filter(name__icontains=home_team).first()
    a_team = Team.objects.filter(name__icontains=away_team).first()

    if not h_team or not a_team:
        return Response({
            "error": "Team not found", 
            "details": f"Searched for '{home_team}' and '{away_team}'"
        }, status=404)

    # Make prediction
    result = predictor.predict(h_team, a_team, timezone.now())

    if not result:
        return Response({"error": "Prediction failed (insufficient data)"}, status=500)

    result['match'] = f"{h_team.name} vs {a_team.name}"
    
    return Response(result)

def home(request):
    """ Serves main HTML page """
    return render(request, 'index.html')
