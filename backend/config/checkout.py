"""Local Razorpay sandbox. Start Django with --settings=config.checkout."""
import os
from dotenv import dotenv_values

from .settings import *  # noqa: F403

_values = dotenv_values(BASE_DIR / ".env")
RAZORPAY_TEST_MODE = True
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID") or _values.get("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET") or _values.get("RAZORPAY_KEY_SECRET")
