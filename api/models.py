from django.db import models

class Team(models.Model):
    name = models.CharField(max_length=100, unique=True)
    fotmob_id = models.IntegerField(unique=True, null=True, blank=True)

    def __str__(self):
        return self.name

class Match(models.Model):
    # Identification
    fotmob_id = models.IntegerField(unique=True)
    date = models.DateTimeField()
    
    # Relationships
    home_team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='home_matches')
    away_team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='away_matches')
    
    # Final Score (Machine Learning Target Variable); NULL until the match is finished
    home_score = models.IntegerField(null=True, blank=True)
    away_score = models.IntegerField(null=True, blank=True)
    
    # Match Statistics (Predictive Features)
    # Represents Expected Goals (xG) metrics
    home_xg = models.FloatField(null=True, blank=True)
    away_xg = models.FloatField(null=True, blank=True)
    
    home_possession = models.FloatField(null=True, blank=True)
    away_possession = models.FloatField(null=True, blank=True)
    
    home_shots = models.IntegerField(null=True, blank=True)
    away_shots = models.IntegerField(null=True, blank=True)
    
    home_shots_on_target = models.IntegerField(null=True, blank=True)
    away_shots_on_target = models.IntegerField(null=True, blank=True)

    status = models.CharField(max_length=50, null=True, blank=True)

    def __str__(self):
        return f"{self.home_team} {self.home_score}-{self.away_score} {self.away_team}"

class PlayerPerformance(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name='player_stats')
    player_name = models.CharField(max_length=150)
    team = models.ForeignKey(Team, on_delete=models.CASCADE)
    
    # FotMob Rating 
    rating = models.FloatField(null=True, blank=True)
    minutes_played = models.IntegerField(default=0)
    is_starter = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.player_name} - {self.match}"
