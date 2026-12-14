"""Run locally from backend after the first successful deployment."""
from getpass import getpass
import os
import sys
import secrets

os.environ["DATABASE_URL"] = getpass("Paste your direct Neon connection string (hidden): ").strip()
os.environ["DJANGO_SETTINGS_MODULE"] = "config.production"
os.environ["RENDER_EXTERNAL_HOSTNAME"] = "localhost"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(60)

from django.core.management import execute_from_command_line
execute_from_command_line([sys.argv[0], "createsuperuser"])
