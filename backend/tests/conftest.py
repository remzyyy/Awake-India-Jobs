import os
import tempfile

# Must run before anything imports app.core, so tests never touch the real awake.db.
TEST_DB = os.path.join(tempfile.gettempdir(), "awake_pytest.db")
os.environ["DATABASE_URL"] = "sqlite:///" + TEST_DB.replace("\\", "/")
os.environ["RATE_LIMIT_ENABLED"] = "false"
# Never send real email or WhatsApp from tests, whatever backend/.env says; tests read codes from the response.
os.environ["SMTP_HOST"] = ""
os.environ["WHATSAPP_TOKEN"] = ""
os.environ["DEV_OTP_IN_RESPONSE"] = "true"
os.environ["JOB_IMPORT_ENABLED"] = "false"  # never call real job boards from tests
os.environ["ASSISTANT_WEB_FALLBACK"] = "false"  # never call Wikipedia from tests
os.environ["OPENAI_API_KEY"] = ""

import pytest  # noqa: E402

from app.core import settings  # noqa: E402


@pytest.fixture(autouse=True)
def _no_login_otp_by_default():
    """Most tests log in with just a password. The OTP step has its own test (test_zz_login_otp.py)."""
    old = settings.CANDIDATE_LOGIN_OTP, settings.SIGNUP_EMAIL_OTP
    settings.CANDIDATE_LOGIN_OTP = False
    settings.SIGNUP_EMAIL_OTP = False  # signup verification has its own test (test_zz_signup_otp.py)
    yield
    settings.CANDIDATE_LOGIN_OTP, settings.SIGNUP_EMAIL_OTP = old
