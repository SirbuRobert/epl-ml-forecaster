from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Team, Match
from .ml.predictor import FootballPredictor
from django.utils import timezone
from django.db.models import Q
from django.shortcuts import render

# Initialize global prediction engine (Singleton-like pattern for performance)
predictor = FootballPredictor()

@api_view(['GET'])
def get_teams(request):
    """ Fetch a robust list of all configured teams """
    teams = Team.objects.all().values('id', 'name')
    return Response(list(teams))

@api_view(['GET'])
def get_matches(request):
    """ Fetch the most recent 50 concluded matches for analysis """
    matches = Match.objects.filter(status='FT').order_by('-date')[:50]
    
    # Construct structured response payload
    data = []
    for m in matches:
        # Resolve team entities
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

@api_view(['GET'])
def predict_match(request, home_team, away_team):
    """
    Expose Machine Learning prediction engine.
    Example URL path: /api/predict/Arsenal/Brentford
    """
    # Lookup designated teams
    h_team = Team.objects.filter(name__icontains=home_team).first()
    a_team = Team.objects.filter(name__icontains=away_team).first()

    if not h_team or not a_team:
        return Response({
            "error": "Team not found", 
            "details": f"Searched for '{home_team}' and '{away_team}'"
        }, status=404)

    # Perform advanced feature derivation and probability calculation
    result = predictor.predict(h_team, a_team, timezone.now())

    if not result:
        return Response({"error": "Prediction failed (insufficient data)"}, status=500)

    result['match'] = f"{h_team.name} vs {a_team.name}"
    
    return Response(result)

def home(request):
    """ Entrypoint interface serving the main SPA payload """
    return render(request, 'index.html')
