"""Authentication and role-check views using Simple JWT + HttpOnly refresh cookie."""

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .permissions import IsAdminRole, IsDoctor, IsPatient, IsVerifiedDoctor
from .serializers import LoginSerializer, RegisterSerializer, UserSerializer


def _is_trusted_cookie_origin(request: Request) -> bool:
    """
    Validate Origin header when a cookie-based refresh/logout request arrives.
    Prevents untrusted cross-origin sites from triggering cookie-based actions.
    """
    origin = request.META.get("HTTP_ORIGIN")
    if not origin:
        return True
    allowed = set(settings.CORS_ALLOWED_ORIGINS) | set(settings.CSRF_TRUSTED_ORIGINS)
    return origin in allowed


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.JWT_REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.JWT_REFRESH_COOKIE_SECURE,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path="/api/auth/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.JWT_REFRESH_COOKIE_NAME,
        path="/api/auth/",
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )


class RegisterView(APIView):
    """POST /api/auth/register/ — Register a Patient or unverified Doctor."""

    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "user": UserSerializer(user).data,
                "access": str(refresh.access_token),
            },
            status=status.HTTP_201_CREATED,
        )
        _set_refresh_cookie(response, str(refresh))
        return response


class LoginView(APIView):
    """POST /api/auth/login/ — Authenticate user and issue JWT tokens."""

    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "user": UserSerializer(user).data,
                "access": str(refresh.access_token),
            },
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, str(refresh))
        return response


class CookieTokenRefreshView(APIView):
    """POST /api/auth/token/refresh/ — Issue a new access token from HttpOnly cookie."""

    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        if not _is_trusted_cookie_origin(request):
            return Response(
                {"detail": "Untrusted origin for cookie refresh."},
                status=status.HTTP_403_FORBIDDEN,
            )
        raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME) or request.data.get("refresh")
        if not raw_refresh:
            return Response(
                {"detail": "Refresh token not provided."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            old_refresh = RefreshToken(raw_refresh)
            access_token = str(old_refresh.access_token)

            if settings.SIMPLE_JWT.get("ROTATE_REFRESH_TOKENS"):
                if settings.SIMPLE_JWT.get("BLACKLIST_AFTER_ROTATION"):
                    old_refresh.blacklist()

                user = User.objects.get(id=old_refresh["user_id"])
                new_refresh = RefreshToken.for_user(user)
                access_token = str(new_refresh.access_token)
                response = Response({"access": access_token}, status=status.HTTP_200_OK)
                _set_refresh_cookie(response, str(new_refresh))
                return response

            return Response({"access": access_token}, status=status.HTTP_200_OK)
        except (TokenError, User.DoesNotExist):
            response = Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            _clear_refresh_cookie(response)
            return response


class LogoutView(APIView):
    """POST /api/auth/logout/ — Blacklist refresh token and clear cookie."""

    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        if not _is_trusted_cookie_origin(request):
            return Response(
                {"detail": "Untrusted origin for cookie refresh."},
                status=status.HTTP_403_FORBIDDEN,
            )
        raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME) or request.data.get("refresh")
        if raw_refresh:
            try:
                token = RefreshToken(raw_refresh)
                token.blacklist()
            except TokenError:
                pass
        response = Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)
        _clear_refresh_cookie(response)
        return response


class MeView(APIView):
    """GET /api/auth/me/ — Return the authenticated user's details."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)


class PatientOnlyPingView(APIView):
    """GET /api/auth/role-check/patient/ — Patient role verification endpoint."""

    permission_classes = [IsPatient]

    def get(self, request: Request) -> Response:
        return Response({"detail": "Patient access granted.", "role": request.user.role})


class DoctorOnlyPingView(APIView):
    """GET /api/auth/role-check/doctor/ — Doctor role verification endpoint."""

    permission_classes = [IsDoctor]

    def get(self, request: Request) -> Response:
        return Response(
            {
                "detail": "Doctor access granted.",
                "role": request.user.role,
                "is_verified": request.user.is_verified,
            }
        )


class VerifiedDoctorOnlyPingView(APIView):
    """GET /api/auth/role-check/verified-doctor/ — Verified doctor gate."""

    permission_classes = [IsVerifiedDoctor]

    def get(self, request: Request) -> Response:
        return Response({"detail": "Verified doctor consultation access granted."})


class AdminOnlyPingView(APIView):
    """GET /api/auth/role-check/admin/ — Admin role verification endpoint."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        return Response({"detail": "Admin access granted.", "role": request.user.role})
