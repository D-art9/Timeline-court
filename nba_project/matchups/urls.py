from django.urls import path
from .views import MatchupSimulationView, MatchupAIAnalystView, MLMatchupSimulationView, GuestSimulationView

urlpatterns = [
    path('simulate/', MatchupSimulationView.as_view(), name='matchup-simulate'),
    path('ai/analyze/', MatchupAIAnalystView.as_view(), name='ai-analyst'),
    path('guest/simulate/', GuestSimulationView.as_view(), name='guest-simulate'),
    path('ml/simulate/', MLMatchupSimulationView.as_view(), name='ml-matchup-simulate'),
]
