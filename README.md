# google-chat-broker

A CLI tool for sending Google Chat messages from the terminal — immediately, on a schedule, or on a recurring cron basis. Everything is configured through environment variables in a `.env` file: space aliases, message templates, cron schedules, and credentials paths.

Built to automate daily log messages to bots like [DailyBot](https://www.dailybot.com/), but works for any Google Chat space or DM.

---

## Features

- **Send now** — send a message to any space or bot by alias or raw space ID
- **One-off schedule** — send a message at a specific future time (`09:30` or `2025-06-01 17:00`)
- **Recurring cron jobs** — define jobs in `.env`, register them in the system crontab with one command
- **Alias system** — map friendly names (`dailybot`, `team`) to space IDs in `.env`
- **Message templates** — use `{date}`, `{time}`, `{datetime}` placeholders in messages
- **Fully env-driven** — no separate config files; everything lives in `.env`

---

## Requirements

- Python 3.9+
- macOS or Linux (cron support)
- A Google Cloud project with the **Google Chat API** enabled

---

## Installation

```bash
git clone https://github.com/yourname/google-chat-broker.git
cd google-chat-broker
python3 -m venv .venv
.venv/bin/pip install -e .
```

Add `gcb` to your shell so you can run it from anywhere:

```bash
# Add to ~/.zshrc or ~/.bashrc
alias gcb=~/google-chat-broker/.venv/bin/gcb
```

---

## Google Cloud Setup (one-time)

1. Go to [console.cloud.google.com](https://console.cloud.google.com/)
2. Create a new project (or use an existing one)
3. Navigate to **APIs & Services → Library** → search for **Google Chat API** → Enable it
4. Go to **APIs & Services → Credentials** → **Create Credentials → OAuth 2.0 Client ID**
5. Choose **Desktop application** as the application type
6. Download the JSON file and save it to `~/.gcb/credentials.json`
   (or set `GCB_CREDENTIALS_FILE` in your `.env` to a custom path)

---

## Configuration

Copy the example and fill in your values:

```bash
cp .env.example .env
```

```env
# ── Auth ──────────────────────────────────────────────────────────────────────
GCB_CREDENTIALS_FILE=~/.gcb/credentials.json   # path to OAuth client JSON
GCB_TOKEN_FILE=~/.gcb/token.json               # cached token (auto-managed)

# ── Aliases ───────────────────────────────────────────────────────────────────
# Map a name to a Google Chat space ID.
# Run `gcb spaces` after authenticating to find your space IDs.
GCB_ALIAS_DAILYBOT=spaces/AAABBBCCC111
GCB_ALIAS_TEAM=spaces/DDDEEEFFF222
GCB_ALIAS_JOHN=spaces/GGGHHH333

# ── Cron Jobs ─────────────────────────────────────────────────────────────────
# Each job needs TARGET, MESSAGE, and CRON.
# Job names must be a single word (no underscores).

GCB_JOB_STANDUP_TARGET=dailybot
GCB_JOB_STANDUP_MESSAGE=Good morning! Starting work now. Date: {date}
GCB_JOB_STANDUP_CRON=0 9 * * 1-5

GCB_JOB_EOD_TARGET=team
GCB_JOB_EOD_MESSAGE=EOD: wrapping up for today at {time}
GCB_JOB_EOD_CRON=0 17 * * 1-5
```

The `.env` file is loaded from the current working directory. To use a global config, place it at `~/.gcb/.env` or set `GCB_ENV_FILE=/path/to/.env`.

---

## Usage

### Authenticate

```bash
gcb auth
```

Opens a browser window to complete the Google OAuth flow. The token is cached at `GCB_TOKEN_FILE` and auto-refreshed on subsequent runs — you only need to do this once.

---

### Find your space IDs

```bash
gcb spaces
```

Lists all Google Chat spaces and DMs you belong to. Copy a space ID and set it as an alias in `.env`.

---

### Send a message now

```bash
# by alias
gcb send dailybot "Hello from the terminal!"

# by raw space ID
gcb send spaces/AAABBBCCC111 "Hello!"

# aliases resolve from GCB_ALIAS_* in .env
gcb send team "Heads up — deploying in 5 minutes"
```

---

### Schedule a one-off message

```bash
# send today at 09:30
gcb schedule dailybot "Morning check-in" --at "09:30"

# send on a specific date and time
gcb schedule team "Release complete!" --at "2025-06-01 17:00"
```

This blocks the terminal until the message is sent. Use a background shell (`&`) or a cron job for fire-and-forget scheduling.

---

### Manage recurring cron jobs

Define jobs in `.env` with `GCB_JOB_<NAME>_TARGET`, `GCB_JOB_<NAME>_MESSAGE`, and `GCB_JOB_<NAME>_CRON`, then:

```bash
# list all jobs defined in .env
gcb jobs

# test a job immediately before scheduling it
gcb run standup

# install all jobs into the system crontab
gcb cron install

# install a single job
gcb cron install standup

# list all gcb-managed cron entries
gcb cron list

# remove a job from the crontab
gcb cron remove standup
```

Installed cron entries look like this in your crontab:

```
0 9 * * 1-5  /path/to/gcb run standup  # gcb:standup
```

The `# gcb:<name>` tag is how the tool tracks its own entries — it will never touch other cron entries.

---

## Message placeholders

The following placeholders are replaced at send time in any message:

| Placeholder | Example output |
|---|---|
| `{date}` | `2025-06-01` |
| `{time}` | `09:00` |
| `{datetime}` | `2025-06-01 09:00` |

```env
GCB_JOB_STANDUP_MESSAGE=Standup for {date}: starting now
```

---

## Environment variable reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `GCB_CREDENTIALS_FILE` | Yes | `~/.gcb/credentials.json` | OAuth 2.0 client credentials JSON |
| `GCB_TOKEN_FILE` | No | `~/.gcb/token.json` | Cached OAuth token path |
| `GCB_ENV_FILE` | No | — | Override `.env` file location |
| `GCB_ALIAS_<NAME>` | No | — | Map alias name to `spaces/XXXX` |
| `GCB_JOB_<NAME>_TARGET` | Per job | — | Alias or space ID for a cron job |
| `GCB_JOB_<NAME>_MESSAGE` | Per job | — | Message template for a cron job |
| `GCB_JOB_<NAME>_CRON` | Per job | — | 5-field cron expression |

> **Note on job names:** names must be a single alphanumeric word (e.g. `STANDUP`, `EOD`, `MORNING`). Names with underscores (e.g. `STANDUP_AM`) are not supported because `_` is used as the separator between job name and field name.

---

## Project structure

```
google-chat-broker/
├── pyproject.toml       # package config, defines the gcb entry point
├── .env.example         # annotated config template
└── gcb/
    ├── main.py          # Click CLI — all commands
    ├── config.py        # .env loading, alias resolution, job parsing
    ├── auth.py          # Google OAuth 2.0 (browser flow + token cache)
    ├── chat.py          # Google Chat API (send message, list spaces)
    └── cron.py          # system crontab management
```

---

## Troubleshooting

**`OAuth credentials not found`**
Download the credentials JSON from Google Cloud Console → save to `~/.gcb/credentials.json` (or set `GCB_CREDENTIALS_FILE`).

**`Unknown target 'dailybot'`**
Add `GCB_ALIAS_DAILYBOT=spaces/XXXX` to your `.env`. Run `gcb spaces` to find the right ID.

**Cron job runs but message is not sent**
The cron environment may not load your `.env`. Set `GCB_ENV_FILE` to an absolute path in your crontab, or ensure `~/.gcb/.env` exists with your config.

**Re-authentication needed**
If the token is revoked or scopes change, delete `~/.gcb/token.json` and run `gcb auth` again.

---

## License

MIT
