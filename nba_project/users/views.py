from rest_framework import generics
from django.contrib.auth.models import User
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from .serializers import RegisterSerializer, UserProfileSerializer

class RegisterView(generics.CreateAPIView):
    """
    Endpoint to register a new user profile.
    """
    queryset = User.objects.all()
    permission_classes = [AllowAny]
    throttle_scope = 'auth'
    serializer_class = RegisterSerializer


class UserProfileView(APIView):
    """
    Retrieves the authenticated user's profile info, including saved teams and simulations.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)


from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


class ThrottledTokenObtainPairView(TokenObtainPairView):
    """Login endpoint with a per-IP rate limit to slow down password guessing."""
    throttle_scope = 'auth'


class ThrottledTokenRefreshView(TokenRefreshView):
    throttle_scope = 'auth'
