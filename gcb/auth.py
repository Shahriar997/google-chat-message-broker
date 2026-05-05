"""Google OAuth 2.0 flow. Token is cached and auto-refreshed."""

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from gcb.config import credentials_path, token_path

SCOPES = [
    "https://www.googleapis.com/auth/chat.messages.create",
    "https://www.googleapis.com/auth/chat.spaces.readonly",
]


def get_credentials() -> Credentials:
    creds_file = credentials_path()
    tok_file = token_path()

    creds: Credentials | None = None

    if tok_file.exists():
        creds = Credentials.from_authorized_user_file(str(tok_file), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not creds_file.exists():
            raise FileNotFoundError(
                f"OAuth credentials not found at: {creds_file}\n\n"
                "Steps to get credentials:\n"
                "  1. Open https://console.cloud.google.com/\n"
                "  2. Create a project, enable the Google Chat API\n"
                "  3. Go to APIs & Services → Credentials\n"
                "  4. Create OAuth 2.0 Client ID → Desktop application\n"
                f"  5. Download JSON and save to: {creds_file}\n"
                "  6. Set GCB_CREDENTIALS_FILE in .env if using a custom path\n"
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), SCOPES)
        creds = flow.run_local_server(port=0)

    tok_file.parent.mkdir(parents=True, exist_ok=True)
    tok_file.write_text(creds.to_json())
    return creds
