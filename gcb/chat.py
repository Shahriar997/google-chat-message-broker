"""Thin wrapper around the Google Chat REST API."""

from googleapiclient.discovery import build

from gcb.auth import get_credentials


def _service():
    return build("chat", "v1", credentials=get_credentials())


def send_message(space_id: str, text: str) -> dict:
    """Send a text message to a space. Returns the created message resource."""
    return (
        _service()
        .spaces()
        .messages()
        .create(parent=space_id, body={"text": text})
        .execute()
    )


def list_spaces() -> list[dict]:
    """Return all spaces/DMs the authenticated user is a member of."""
    svc = _service()
    spaces = []
    page_token = None
    while True:
        resp = svc.spaces().list(pageToken=page_token).execute()
        spaces.extend(resp.get("spaces", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return spaces
