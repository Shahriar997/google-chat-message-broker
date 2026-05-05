# google-chat-broker — Claude context

## What this project is

A CLI tool (`gcb`) that sends Google Chat messages from the terminal, supporting
immediate sends, one-off scheduled sends, and recurring cron jobs. Everything —
targets, credentials paths, job schedules, message templates — is configured
through environment variables loaded from a `.env` file.

The primary use case that started this project: sending automated daily log /
standup messages to DailyBot on Google Chat.

## Project layout

```
google-chat-broker/
├── pyproject.toml          # build config, entry point: gcb → gcb.main:cli
├── .env.example            # annotated template for the user's .env
├── .venv/                  # local venv (created by python3 -m venv .venv)
└── gcb/
    ├── __init__.py
    ├── main.py             # Click CLI — all commands live here
    ├── config.py           # .env loader, alias resolver, job parser
    ├── auth.py             # Google OAuth 2.0 (browser flow, token cache)
    ├── chat.py             # Google Chat API wrapper (send, list spaces)
    └── cron.py             # system crontab read/write/list/remove
```

## Install & run

```bash
cd ~/google-chat-broker
python3 -m venv .venv
.venv/bin/pip install -e .
# add to shell: alias gcb=~/google-chat-broker/.venv/bin/gcb
```

## Environment variable schema

All config is read from `.env` (priority: `$GCB_ENV_FILE` > `./.env` >
`~/.gcb/.env`). Variables are loaded in `config.load_env()` which is called at
the top of every CLI invocation.

| Variable | Purpose |
|---|---|
| `GCB_CREDENTIALS_FILE` | Path to OAuth client JSON from Google Cloud. Default: `~/.gcb/credentials.json` |
| `GCB_TOKEN_FILE` | Where to cache the OAuth token. Default: `~/.gcb/token.json` |
| `GCB_ALIAS_<NAME>` | Maps a friendly alias to a `spaces/XXXX` space ID |
| `GCB_JOB_<NAME>_TARGET` | Alias or space ID for a recurring job |
| `GCB_JOB_<NAME>_MESSAGE` | Message template — supports `{date}`, `{time}`, `{datetime}` |
| `GCB_JOB_<NAME>_CRON` | Standard 5-field cron expression |

Job names must be a single word (no underscores) because parsing splits on `_`
to separate job name from field name.

## CLI commands

```
gcb auth                            # OAuth browser flow, caches token
gcb spaces                          # list all Chat spaces/DMs the user belongs to
gcb send <target> "<message>"       # send immediately
gcb schedule <target> "<message>" --at "HH:MM" or "YYYY-MM-DD HH:MM"
gcb jobs                            # list jobs parsed from .env
gcb run <job>                       # execute a job right now (testing)
gcb cron install [job]              # register job(s) in system crontab
gcb cron list                       # list gcb-managed crontab entries
gcb cron remove <job>               # remove a job from crontab
```

## How the pieces connect

1. `main.py` calls `cfg.load_env()` on every invocation — this populates env from
   the `.env` file so all subsequent calls to `os.environ.get()` work correctly.
2. `config.resolve_target(name)` converts an alias to `spaces/XXXX` or passes a
   raw space ID through unchanged.
3. `chat.send_message(space_id, text)` calls `auth.get_credentials()` which
   refreshes the token automatically; no re-auth needed after the first `gcb auth`.
4. `cron.install_job(name, cron_expr, gcb_args)` resolves the `gcb` binary path
   via `shutil.which("gcb")` and appends a tagged line to the user's crontab.
   The tag format is `# gcb:<jobname>` — used for idempotent install and safe removal.
5. When cron fires, it runs `gcb run <jobname>`, which re-reads `.env`, resolves
   the target, renders the message template (inserting `{date}`/`{time}`), and
   sends via the Chat API.

## Known constraints / things to watch

- **Job name restriction**: job names must be a single `[A-Z0-9]+` word. A name
  like `STANDUP_AM` would be misparse because `_AM` could look like a field.
  Workaround: use `STANDUPAM` or `MORNINGSTANDUP`.
- **Cron PATH**: when cron fires, the shell PATH may not include the venv. The
  cron entry uses the full resolved path to `gcb` (from `shutil.which`) to avoid
  this. If the user moves the venv, they need to `gcb cron remove <job>` and
  `gcb cron install <job>` to re-register with the new path.
- **`gcb schedule` blocks**: it uses `time.sleep()` in the foreground. For
  fire-and-forget one-offs, the user should run it in a background shell or use
  the cron approach.
- **OAuth scopes**: `chat.messages.create` + `chat.spaces.readonly`. If new
  features need additional scopes (e.g., reading messages), delete `token.json`
  and re-run `gcb auth` so the user re-consents.
- **Python 3.9+** required (uses `dict[str, str]` type hints and walrus operator).

## Possible next features (not yet built)

- `gcb schedule` non-blocking mode (background thread or subprocess detach)
- Multi-line / card message support (Google Chat card format)
- `gcb jobs enable/disable` to toggle jobs without editing .env
- `GCB_JOB_<NAME>_DAYS` shorthand (mon-fri) as an alternative to raw cron
- Read DailyBot responses back (requires `chat.messages.readonly` scope)
