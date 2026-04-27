# GW2 Build Checker

Monitors the Guild Wars 2 build number via the official API and notifies a Discord webhook when a new build is detected. Optionally runs a configurable list of sub-scripts that can report additional findings.

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your Discord webhook URL and optional sub-scripts

# 3. Run
python check_build.py
```

On the **first run**, the current build number is saved as a baseline — no notifications are sent.  
On every **subsequent run**, if the build number has changed, a Discord notification is sent and all configured sub-scripts are executed.

---

## Project Structure

```
gw2-build-checker/
├── check_build.py          # Main entry point
├── script_result.py        # Shared data structure for sub-scripts
├── example_sub_script.py   # A fully-commented sub-script template
├── .env.example            # Environment variable template
├── .env                    # Your local config (not committed)
├── build_number.json       # Persisted build number (auto-created)
├── requirements.txt
└── logs/
    └── checker.log         # Append-only run log
```

---

## .env Reference

| Variable              | Required | Description                                                        |
|-----------------------|----------|--------------------------------------------------------------------|
| `DISCORD_WEBHOOK_URL` | Yes      | Full Discord webhook URL                                           |
| `SUB_SCRIPTS`         | No       | Comma-separated paths to sub-scripts, run on each new build       |

---

## Writing a Sub-Script

Sub-scripts are **any executable** (Python or otherwise) that:

1. Does its work.
2. Prints a `ScriptResult` JSON payload to **stdout**.
3. Exits **0** (use `ScriptResult.failure()` for handled errors — don't exit non-zero).

### JSON Schema

#### No change
```json
{"status": "none"}
```
Empty stdout is also interpreted as "none".

#### Something to report
```json
{
  "status": "report",
  "messages": [
    "First Discord message (supports **markdown**)",
    "Second message — posted separately"
  ],
  "metadata": {"optional": "debug info, not sent to Discord"}
}
```

#### Handled failure
```json
{
  "status": "failure",
  "error": "Human-readable description of what went wrong",
  "metadata": {"optional": "debug context"}
}
```

### Python Helper

Python sub-scripts can import `ScriptResult` directly:

```python
from script_result import ScriptResult
import sys

# Nothing to report
print(ScriptResult.none().to_json())
sys.exit(0)

# Report messages to Discord
result = ScriptResult.report(["📦 Mystic Coin prices dropped 20%!"])
print(result.to_json())
sys.exit(0)

# Report a failure
result = ScriptResult.failure("Trading post API unreachable.")
print(result.to_json())
sys.exit(0)
```

See `example_sub_script.py` for a fully-annotated template.

---

## Logging

All runs are appended to `logs/checker.log` and echoed to stdout.

Each run logs:
- Whether a new build was found
- Discord notification success/failure for each message
- Which sub-scripts ran and their returned status
- Any errors encountered

---

## Automation

Run on a schedule using cron (Linux/macOS):

```cron
# Check every 15 minutes
*/15 * * * * /usr/bin/python3 /path/to/gw2-build-checker/check_build.py
```

Or with Windows Task Scheduler, point it at `python check_build.py`.
