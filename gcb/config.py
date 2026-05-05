"""
Config loader. Reads .env from CWD, then ~/.gcb/.env, then falls back to env vars.
All runtime config is sourced exclusively from environment variables after load.
"""

import os
import re
from pathlib import Path

from dotenv import load_dotenv

# Fields that terminate a job name in GCB_JOB_<NAME>_<FIELD>
_JOB_FIELDS = {"TARGET", "MESSAGE", "CRON"}


def load_env() -> Path:
    """Load .env file. Priority: $GCB_ENV_FILE > ./.env > ~/.gcb/.env"""
    if override := os.environ.get("GCB_ENV_FILE"):
        path = Path(override).expanduser()
    else:
        cwd_env = Path.cwd() / ".env"
        path = cwd_env if cwd_env.exists() else Path.home() / ".gcb" / ".env"

    if path.exists():
        load_dotenv(path, override=False)

    return path


def credentials_path() -> Path:
    return Path(os.environ.get("GCB_CREDENTIALS_FILE", "~/.gcb/credentials.json")).expanduser()


def token_path() -> Path:
    return Path(os.environ.get("GCB_TOKEN_FILE", "~/.gcb/token.json")).expanduser()


def resolve_target(alias_or_id: str) -> str:
    """Return the space ID for an alias, or the value as-is if it looks like a space ID."""
    if alias_or_id.startswith("spaces/"):
        return alias_or_id
    key = f"GCB_ALIAS_{alias_or_id.upper()}"
    space_id = os.environ.get(key)
    if not space_id:
        raise ValueError(
            f"Unknown target '{alias_or_id}'. "
            f"Either use a full space ID (spaces/XXX) or define {key} in your .env."
        )
    return space_id


def all_aliases() -> dict[str, str]:
    """Return {alias_name: space_id} for all GCB_ALIAS_* vars."""
    prefix = "GCB_ALIAS_"
    return {
        k[len(prefix):].lower(): v
        for k, v in os.environ.items()
        if k.startswith(prefix)
    }


def all_jobs() -> dict[str, dict]:
    """
    Parse all GCB_JOB_<NAME>_<FIELD> vars into {job_name: {field: value}}.
    Job names are single words (no underscores). Field is the last segment.
    e.g. GCB_JOB_STANDUP_TARGET → job=STANDUP, field=TARGET
    """
    pattern = re.compile(r"^GCB_JOB_([A-Z0-9]+)_([A-Z]+)$")
    jobs: dict[str, dict] = {}
    for key, val in os.environ.items():
        m = pattern.match(key)
        if m:
            job_name, field = m.group(1).lower(), m.group(2).lower()
            jobs.setdefault(job_name, {})[field] = val
    return jobs


def get_job(name: str) -> dict:
    """Return config for a single job by name (case-insensitive)."""
    jobs = all_jobs()
    key = name.lower()
    if key not in jobs:
        raise ValueError(f"No job named '{name}' found in environment.")
    return jobs[key]
