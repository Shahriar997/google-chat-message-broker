"""
google-chat-broker CLI  (gcb)

Commands
────────
  gcb auth                       Authenticate with Google (opens browser once)
  gcb spaces                     List all spaces/DMs you are a member of
  gcb send <target> <message>    Send a message now
  gcb schedule <target> <msg>    Send a message at a specific date/time (one-off)
  gcb jobs                       List jobs defined in .env
  gcb run <job>                  Execute a job immediately (good for testing)
  gcb cron install [job]         Register job(s) in the system crontab
  gcb cron list                  List all gcb-managed cron entries
  gcb cron remove <job>          Remove a job from the system crontab
"""

import sys
import time
from datetime import datetime

import click
from rich.console import Console
from rich.table import Table

import gcb.config as cfg
import gcb.cron as cron_mgr
from gcb.chat import list_spaces, send_message

console = Console()


# ── helpers ──────────────────────────────────────────────────────────────────

def _render_message(template: str) -> str:
    now = datetime.now()
    return template.format(
        date=now.strftime("%Y-%m-%d"),
        time=now.strftime("%H:%M"),
        datetime=now.strftime("%Y-%m-%d %H:%M"),
    )


def _do_send(target: str, message: str) -> None:
    space_id = cfg.resolve_target(target)
    text = _render_message(message)
    result = send_message(space_id, text)
    console.print(f"[green]✓ Sent[/green] → [cyan]{space_id}[/cyan]")
    console.print(f"  [dim]{result.get('name')}[/dim]")


# ── root group ───────────────────────────────────────────────────────────────

@click.group()
@click.pass_context
def cli(ctx: click.Context) -> None:
    """google-chat-broker — send & schedule Google Chat messages from the CLI."""
    ctx.ensure_object(dict)
    cfg.load_env()


# ── auth ─────────────────────────────────────────────────────────────────────

@cli.command()
def auth() -> None:
    """Authenticate with Google Chat (browser flow, token cached for future runs)."""
    from gcb.auth import get_credentials
    try:
        get_credentials()
        console.print("[green]✓ Authentication successful. Token cached.[/green]")
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        sys.exit(1)


# ── spaces ───────────────────────────────────────────────────────────────────

@cli.command()
def spaces() -> None:
    """List all Google Chat spaces and DMs you belong to."""
    try:
        items = list_spaces()
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        sys.exit(1)

    table = Table(title="Google Chat Spaces / DMs")
    table.add_column("Space ID (use as alias target)", style="cyan", no_wrap=True)
    table.add_column("Display Name", style="white")
    table.add_column("Type", style="yellow")

    for s in items:
        table.add_row(
            s.get("name", ""),
            s.get("displayName") or "[dim](DM)[/dim]",
            s.get("spaceType") or s.get("type", ""),
        )

    console.print(table)
    console.print(
        "\n[dim]Copy a Space ID and set GCB_ALIAS_<NAME>=<space_id> in your .env.[/dim]"
    )


# ── send ─────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("target")
@click.argument("message")
def send(target: str, message: str) -> None:
    """Send a message to TARGET now.

    TARGET can be an alias (defined as GCB_ALIAS_<NAME> in .env) or a raw
    space ID like spaces/XXXXXXX.

    \b
    Examples:
      gcb send dailybot "Hello!"
      gcb send spaces/AAABBBCCC "Hello!"
    """
    try:
        _do_send(target, message)
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        sys.exit(1)


# ── schedule (one-off) ───────────────────────────────────────────────────────

@cli.command("schedule")
@click.argument("target")
@click.argument("message")
@click.option(
    "--at",
    "send_at",
    required=True,
    metavar="DATETIME",
    help='When to send, e.g. "2025-06-01 09:30" or "09:30" (today).',
)
def schedule_cmd(target: str, message: str, send_at: str) -> None:
    """Schedule a one-off message to TARGET at a specific time.

    Blocks until the message is sent, then exits. Use a cron job or background
    process if you need fire-and-forget scheduling.

    \b
    Examples:
      gcb schedule dailybot "Morning update" --at "09:30"
      gcb schedule team "Release done" --at "2025-06-01 17:00"
    """
    now = datetime.now()

    # Parse "HH:MM" as today, full datetime otherwise
    for fmt in ("%Y-%m-%d %H:%M", "%H:%M"):
        try:
            dt = datetime.strptime(send_at, fmt)
            if fmt == "%H:%M":
                dt = dt.replace(year=now.year, month=now.month, day=now.day)
            break
        except ValueError:
            continue
    else:
        console.print("[red]Cannot parse --at. Use 'HH:MM' or 'YYYY-MM-DD HH:MM'.[/red]")
        sys.exit(1)

    delay = (dt - now).total_seconds()
    if delay < 0:
        console.print(f"[red]That time is in the past ({dt}). Aborting.[/red]")
        sys.exit(1)

    console.print(
        f"[cyan]Scheduled[/cyan] → {dt.strftime('%Y-%m-%d %H:%M')} "
        f"({int(delay)}s from now). Waiting…"
    )

    try:
        time.sleep(delay)
        _do_send(target, message)
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled.[/yellow]")
        sys.exit(0)
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        sys.exit(1)


# ── jobs ─────────────────────────────────────────────────────────────────────

@cli.command()
def jobs() -> None:
    """List all cron jobs defined via GCB_JOB_* in your .env."""
    all_jobs = cfg.all_jobs()
    if not all_jobs:
        console.print("[yellow]No jobs found. Define GCB_JOB_<NAME>_TARGET/MESSAGE/CRON in .env.[/yellow]")
        return

    table = Table(title="Configured Jobs")
    table.add_column("Job", style="cyan")
    table.add_column("Target", style="white")
    table.add_column("Cron", style="yellow")
    table.add_column("Message", style="dim", max_width=50)

    for name, job in sorted(all_jobs.items()):
        table.add_row(
            name,
            job.get("target", "[red]missing[/red]"),
            job.get("cron", "[red]missing[/red]"),
            job.get("message", "[red]missing[/red]"),
        )

    console.print(table)


# ── run ──────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("job_name")
def run(job_name: str) -> None:
    """Execute a job immediately (useful for testing cron jobs manually).

    \b
    Example:
      gcb run standup
    """
    try:
        job = cfg.get_job(job_name)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        sys.exit(1)

    target = job.get("target")
    message = job.get("message")

    if not target or not message:
        console.print(f"[red]Job '{job_name}' is missing TARGET or MESSAGE in .env.[/red]")
        sys.exit(1)

    try:
        _do_send(target, message)
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        sys.exit(1)


# ── cron group ───────────────────────────────────────────────────────────────

@cli.group()
def cron() -> None:
    """Manage system crontab entries for gcb jobs."""


@cron.command("install")
@click.argument("job_name", default="")
def cron_install(job_name: str) -> None:
    """Install job(s) into the system crontab.

    Pass a JOB_NAME to install a single job, or omit to install all jobs
    defined in .env.

    \b
    Example:
      gcb cron install standup
      gcb cron install          # installs all jobs
    """
    all_jobs = cfg.all_jobs()

    targets = (
        {job_name.lower(): all_jobs[job_name.lower()]}
        if job_name and job_name.lower() in all_jobs
        else all_jobs
    )

    if not targets:
        console.print("[yellow]No jobs found to install.[/yellow]")
        return

    for name, job in sorted(targets.items()):
        cron_expr = job.get("cron")
        if not cron_expr:
            console.print(f"[yellow]⚠ Skipping '{name}': no CRON expression defined.[/yellow]")
            continue
        missing = [f for f in ("target", "message") if not job.get(f)]
        if missing:
            console.print(f"[yellow]⚠ Skipping '{name}': missing {', '.join(missing).upper()}.[/yellow]")
            continue

        added = cron_mgr.install_job(name, cron_expr, f"run {name}")
        if added:
            console.print(f"[green]✓ Installed[/green] cron job: [cyan]{name}[/cyan]  [{cron_expr}]")
        else:
            console.print(f"[dim]Already installed: {name}[/dim]")


@cron.command("list")
def cron_list() -> None:
    """List all gcb-managed entries in the system crontab."""
    entries = cron_mgr.list_gcb_jobs()
    if not entries:
        console.print("[dim]No gcb cron jobs installed. Run `gcb cron install`.[/dim]")
        return

    table = Table(title="Installed cron jobs (gcb-managed)")
    table.add_column("Job", style="cyan")
    table.add_column("Cron expression", style="yellow")
    table.add_column("Command", style="dim")

    for e in entries:
        table.add_row(e["job"], e["cron"], e["command"])

    console.print(table)


@cron.command("remove")
@click.argument("job_name")
def cron_remove(job_name: str) -> None:
    """Remove a gcb job from the system crontab.

    \b
    Example:
      gcb cron remove standup
    """
    removed = cron_mgr.remove_job(job_name)
    if removed:
        console.print(f"[green]✓ Removed[/green] cron job: [cyan]{job_name}[/cyan]")
    else:
        console.print(f"[yellow]No cron entry found for '{job_name}'.[/yellow]")


if __name__ == "__main__":
    cli()
