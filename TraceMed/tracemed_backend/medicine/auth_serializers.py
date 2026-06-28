import secrets

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.utils import timezone
from eth_account import Account
from eth_account.messages import encode_defunct
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from web3 import Web3

from .auth_utils import user_roles
from .constants import USER_ROLES
from .services.blockchain_service import (
    BlockchainConfigError,
    BlockchainService,
    BlockchainTransactionError,
)


ROLE_WALLET_SETTINGS = {
    "admin": ("ADMIN_WALLET_ADDRESS", "ADMIN_PRIVATE_KEY", "PRIVATE_KEY"),
    "manufacturer": ("MANUFACTURER_WALLET_ADDRESS", "MANUFACTURER_PRIVATE_KEY"),
    "inspector": ("INSPECTOR_WALLET_ADDRESS", "INSPECTOR_PRIVATE_KEY"),
    "logistics": ("LOGISTICS_WALLET_ADDRESS", "LOGISTICS_PRIVATE_KEY"),
    "pharmacy": ("PHARMACY_WALLET_ADDRESS", "PHARMACY_PRIVATE_KEY"),
}


def user_payload(user):
    payload = {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "roles": user_roles(user),
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
    }
    wallet_address = wallet_address_from_username(user.username)
    if wallet_address:
        payload["wallet_address"] = wallet_address
        payload["auth_method"] = "wallet"
    return payload


def wallet_address_from_username(username):
    text = str(username or "")
    if text.startswith("wallet_0x") and len(text) == 49:
        try:
            return Web3.to_checksum_address(text[7:])
        except ValueError:
            return ""
    return ""


def normalize_wallet_address(wallet):
    try:
        return Web3.to_checksum_address(str(wallet or "").strip())
    except ValueError as exc:
        raise serializers.ValidationError("Invalid wallet address") from exc


def wallet_nonce_cache_key(wallet):
    return f"tracemed_wallet_nonce:{wallet.lower()}"


def role_wallet_mapping():
    mapping = {}
    for role, setting_names in ROLE_WALLET_SETTINGS.items():
        address = ""
        for setting_name in setting_names:
            value = str(getattr(settings, setting_name, "") or "").strip()
            if not value:
                continue
            if setting_name.endswith("_PRIVATE_KEY") or setting_name == "PRIVATE_KEY":
                try:
                    address = Account.from_key(value).address
                except Exception:
                    continue
            else:
                address = value
            break

        if not address:
            continue
        try:
            checksum_address = Web3.to_checksum_address(address)
        except ValueError:
            continue
        mapping[checksum_address.lower()] = {
            "role": role,
            "wallet_address": checksum_address,
        }
    return mapping


def role_for_wallet_from_db(wallet):
    """Check registered_roles MongoDB collection for dynamically registered wallets."""
    try:
        from .db import get_collection
        col = get_collection("registered_roles")
        doc = col.find_one({"wallet": wallet.lower(), "active": True})
        if doc:
            return {
                "role": doc["role"],
                "wallet_address": doc.get("wallet_address", wallet),
                "source": "db",
            }
    except Exception:
        pass
    return None


def role_for_wallet(wallet):
    source = str(getattr(settings, "WALLET_AUTH_ROLE_SOURCE", "contract")).lower()
    if source not in {"contract", "env", "hybrid"}:
        source = "contract"

    if source in {"contract", "hybrid"}:
        try:
            role_config = BlockchainService().role_for_wallet(wallet)
        except (BlockchainConfigError, BlockchainTransactionError, ValueError, TypeError):
            if source == "contract":
                pass  # fall through to DB check
        except Exception:
            if source == "contract":
                pass  # fall through to DB check
        else:
            if role_config:
                return role_config

    if source in {"env", "hybrid"}:
        role_config = role_wallet_mapping().get(wallet.lower())
        if role_config:
            role_config["source"] = "env"
            return role_config

    # Always check MongoDB as final fallback — covers dynamically registered wallets
    role_config = role_for_wallet_from_db(wallet)
    if role_config:
        return role_config

    if source == "contract":
        raise serializers.ValidationError(
            "Wallet không có quyền truy cập. Vui lòng liên hệ admin để được cấp role."
        )

    return None


def wallet_login_message(wallet, nonce, issued_at):
    return (
        "TraceMed Web3 login\n"
        f"Wallet: {wallet}\n"
        f"Nonce: {nonce}\n"
        f"Issued At: {issued_at}"
    )


def get_or_create_wallet_user(wallet, role):
    username = f"wallet_{wallet.lower()}"
    user, _created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": "",
            "is_staff": role == "admin",
            "is_superuser": role == "admin",
        },
    )
    user.is_staff = role == "admin"
    user.is_superuser = role == "admin"
    user.set_unusable_password()
    user.save()

    user.groups.remove(*user.groups.filter(name__in=USER_ROLES))
    if role in USER_ROLES:
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
    return user


def token_payload_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": user_payload(user),
    }


class WalletNonceSerializer(serializers.Serializer):
    wallet = serializers.CharField()

    def validate(self, attrs):
        wallet = normalize_wallet_address(attrs["wallet"])
        role_config = role_for_wallet(wallet)
        if not role_config:
            raise serializers.ValidationError(
                "Wallet is not configured for a TraceMed role"
            )

        nonce = secrets.token_urlsafe(24)
        issued_at = timezone.now().isoformat()
        message = wallet_login_message(wallet, nonce, issued_at)
        expires_in = int(getattr(settings, "WALLET_AUTH_NONCE_TTL_SECONDS", 300))
        cache.set(
            wallet_nonce_cache_key(wallet),
            {
                "message": message,
                "nonce": nonce,
                "wallet": wallet,
                "role": role_config["role"],
                "role_source": role_config.get("source", "unknown"),
                "issued_at": issued_at,
            },
            timeout=expires_in,
        )
        return {
            "wallet": wallet,
            "role": role_config["role"],
            "role_source": role_config.get("source", "unknown"),
            "message": message,
            "nonce": nonce,
            "expires_in": expires_in,
        }


class WalletLoginSerializer(serializers.Serializer):
    wallet = serializers.CharField()
    signature = serializers.CharField()

    def validate(self, attrs):
        wallet = normalize_wallet_address(attrs["wallet"])
        role_config = role_for_wallet(wallet)
        if not role_config:
            raise serializers.ValidationError(
                "Wallet is not configured for a TraceMed role"
            )

        nonce_payload = cache.get(wallet_nonce_cache_key(wallet))
        if not nonce_payload:
            raise serializers.ValidationError(
                "Wallet login nonce is missing or expired"
            )

        message = nonce_payload["message"]
        try:
            recovered = Account.recover_message(
                encode_defunct(text=message),
                signature=attrs["signature"],
            )
            recovered = Web3.to_checksum_address(recovered)
        except Exception as exc:
            raise serializers.ValidationError("Invalid wallet signature") from exc

        if recovered.lower() != wallet.lower():
            raise serializers.ValidationError("Signature does not match wallet")

        cache.delete(wallet_nonce_cache_key(wallet))
        user = get_or_create_wallet_user(wallet, role_config["role"])
        payload = token_payload_for_user(user)
        payload.update({
            "wallet": wallet,
            "role": role_config["role"],
            "role_source": role_config.get("source", "unknown"),
            "auth_method": "wallet",
        })
        return payload


class RefreshSerializer(TokenRefreshSerializer):
    pass
