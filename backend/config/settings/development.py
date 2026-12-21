"""Development Django settings for PharmaTrack."""

from config.env import get_list_env

from .base import *  # noqa: F401, F403

DEBUG = True

CORS_ALLOWED_ORIGINS = get_list_env(
    "CORS_ALLOWED_ORIGINS",
    ["http://localhost:5173", "http://127.0.0.1:5173"],
)
