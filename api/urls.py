from django.urls import path
from .views import get_teams, get_matches, predict_match

urlpatterns = [
    path('teams/', get_teams),
    path('matches/', get_matches),
    path('predict/<str:home_team>/<str:away_team>/', predict_match),
]