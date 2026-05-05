"""
System crontab management for gcb jobs.
Entries are tagged with `# gcb:<jobname>` so they can be listed/removed safely.
"""

import shutil
import subprocess
import sys
from pathlib import Path


_TAG_PREFIX = "# gcb:"


def _gcb_bin() -> str:
    """Resolve the full path to the gcb executable."""
    path = shutil.which("gcb")
    if path:
        return path
    # Fallback: run as a module using the current interpreter
    return f"{sys.executable} -m gcb"


def _read_crontab() -> str:
    result = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if result.returncode == 0:
        return result.stdout
    # Exit code 1 with "no crontab" is normal on some systems
    if "no crontab" in result.stderr.lower():
        return ""
    raise RuntimeError(f"crontab -l failed: {result.stderr.strip()}")


def _write_crontab(content: str) -> None:
    result = subprocess.run(["crontab", "-"], input=content, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"crontab write failed: {result.stderr.strip()}")


def _tag(job_name: str) -> str:
    return f"{_TAG_PREFIX}{job_name.lower()}"


def install_job(job_name: str, cron_expr: str, gcb_args: str) -> bool:
    """
    Add a cron entry for the given job. Returns True if added, False if already present.
    The generated line looks like:
        0 9 * * 1-5  /path/to/gcb run standup  # gcb:standup
    """
    tag = _tag(job_name)
    existing = _read_crontab()

    if tag in existing:
        return False  # already installed

    line = f"{cron_expr}  {_gcb_bin()} {gcb_args}  {tag}\n"
    _write_crontab(existing + line)
    return True


def remove_job(job_name: str) -> bool:
    """Remove all cron entries tagged with the given job name. Returns True if any removed."""
    tag = _tag(job_name)
    existing = _read_crontab()
    lines = existing.splitlines(keepends=True)
    filtered = [l for l in lines if tag not in l]
    if len(filtered) == len(lines):
        return False
    _write_crontab("".join(filtered))
    return True


def list_gcb_jobs() -> list[dict]:
    """Return all gcb-managed cron entries as [{job, cron_expr, command}]."""
    existing = _read_crontab()
    results = []
    for line in existing.splitlines():
        if _TAG_PREFIX not in line:
            continue
        tag_start = line.index(_TAG_PREFIX)
        job_name = line[tag_start + len(_TAG_PREFIX):].strip()
        command_part = line[:tag_start].strip()
        # cron expr is first 5 fields, rest is the command
        parts = command_part.split(None, 5)
        cron_expr = " ".join(parts[:5]) if len(parts) >= 5 else command_part
        command = parts[5] if len(parts) > 5 else ""
        results.append({"job": job_name, "cron": cron_expr, "command": command})
    return results
