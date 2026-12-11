from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Team, Match
from .ml.predictor import FootballPredictor, InsufficientDataError
from django.utils import timezone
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
    matches = Match.objects.filter(status='FT').select_related('home_team', 'away_team').order_by('-date')[:50]
    
    # Construct structured response payload
    data = []
    for m in matches:
        h_name = m.home_team.name
        a_name = m.away_team.name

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
    try:
        h_team = resolve_team(home_team)
        a_team = resolve_team(away_team)
    except Team.DoesNotExist:
        return Response({
            "error": "Team not found", 
            "details": f"Searched for '{home_team}' and '{away_team}'"
        }, status=404)
    except Team.MultipleObjectsReturned as e:
        return Response({"error": "Ambiguous team name", "details": str(e)}, status=400)

    if h_team.id == a_team.id:
        return Response({"error": "Home and away team must be different"}, status=400)

    if predictor.model is None:
        return Response({"error": "Prediction model unavailable"}, status=503)

    # Perform advanced feature derivation and probability calculation
    try:
        result = predictor.predict(h_team, a_team, timezone.now())
    except InsufficientDataError as e:
        return Response({"error": str(e)}, status=422)

    result['match'] = f"{h_team.name} vs {a_team.name}"
    
    return Response(result)


def resolve_team(query):
    """Find a team by id or exact name, falling back to a unique partial name match."""
    if query.isdigit():
        return Team.objects.get(id=int(query))
    try:
        return Team.objects.get(name__iexact=query)
    except Team.DoesNotExist:
        pass
    candidates = list(Team.objects.filter(name__icontains=query).order_by('name'))
    if not candidates:
        raise Team.DoesNotExist(query)
    if len(candidates) > 1:
        names = ", ".join(t.name for t in candidates)
        raise Team.MultipleObjectsReturned(f"'{query}' matches: {names}")
    return candidates[0]

def home(request):
    """ Entrypoint interface serving the main SPA payload """
    return render(request, 'index.html')
