from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from .auth_serializers import (
    RefreshSerializer,
    WalletLoginSerializer,
    WalletNonceSerializer,
    user_payload,
)
from .responses import error_response, success_response


def _wallet_login_response(request):
    serializer = WalletLoginSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(
            "Wallet login failed",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return success_response(serializer.validated_data, message="Wallet login successful")


@api_view(["POST"])
def login_view(request):
    return _wallet_login_response(request)


@api_view(["GET", "POST"])
def wallet_nonce_view(request):
    data = request.query_params if request.method == "GET" else request.data
    serializer = WalletNonceSerializer(data=data)
    if not serializer.is_valid():
        return error_response(
            "Cannot create wallet login nonce",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return success_response(
        serializer.validated_data,
        message="Wallet login message created",
    )


@api_view(["POST"])
def wallet_login_view(request):
    return _wallet_login_response(request)


@api_view(["POST"])
def refresh_view(request):
    serializer = RefreshSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(
            "Token refresh failed",
            errors=serializer.errors,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return success_response(serializer.validated_data, message="Token refreshed")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    return success_response(user_payload(request.user))
