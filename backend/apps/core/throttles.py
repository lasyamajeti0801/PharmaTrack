"""Scoped DRF rate-limiting throttle classes for PharmaTrack."""

from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle


class AuthEndpointThrottle(SimpleRateThrottle):
    """Strict per-IP rate limiter for login, registration, and password reset endpoints."""

    scope = "auth"

    def get_rate(self) -> str | None:
        rates = api_settings.DEFAULT_THROTTLE_RATES or {}
        return rates.get(self.scope)

    def get_cache_key(self, request: object, view: object) -> str | None:
        ident = self.get_ident(request)
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}
