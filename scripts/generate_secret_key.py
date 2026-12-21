"""Generate a cryptographically secure Django SECRET_KEY."""

import secrets


def generate_secret_key(length: int = 50) -> str:
    """Return a URL-safe random secret key."""
    return secrets.token_urlsafe(length)


if __name__ == "__main__":
    print(generate_secret_key())
