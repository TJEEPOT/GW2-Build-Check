#!/usr/bin/env python3
"""
GW2 Build Checker
-----------------
Checks the Guild Wars 2 build number and notifies a Discord webhook
when a new build is detected, then runs any configured sub-scripts.
"""

import json
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

from script_result import ScriptResult, ScriptStatus

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).parent
BUILD_FILE = BASE_DIR / "build_number.json"
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "checker.log"

API_URL = "https://api.guildwars2.com/v2/build"

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_env() -> tuple[str | None, list[str]]:
    """Load and return (webhook_url, list_of_script_paths) from .env."""
    load_dotenv(BASE_DIR / ".env")

    webhook = os.getenv("DISCORD_WEBHOOK_URL", "").strip() or None

    raw_scripts = os.getenv("SUB_SCRIPTS", "").strip()
    scripts = [s.strip() for s in raw_scripts.split(",") if s.strip()] if raw_scripts else []

    return webhook, scripts


def fetch_build_number() -> int:
    """Fetch the current build number from the GW2 API."""
    response = requests.get(API_URL, timeout=10)
    response.raise_for_status()
    return int(response.json()["id"])


def load_stored_build() -> int | None:
    """Return the previously stored build number, or None if not yet stored."""
    if not BUILD_FILE.exists():
        return None
    try:
        data = json.loads(BUILD_FILE.read_text())
        return int(data["build_id"])
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        log.warning("Could not read stored build file: %s", exc)
        return None


def save_build_number(build_id: int) -> None:
    """Persist the given build number to disk."""
    BUILD_FILE.write_text(
        json.dumps({"build_id": build_id, "stored_at": datetime.utcnow().isoformat()}, indent=2)
    )


def send_discord_message(webhook_url: str, content: str) -> bool:
    """
    POST a message to the Discord webhook.
    Returns True on success, False on failure.
    """
    try:
        resp = requests.post(
            webhook_url,
            json={"content": content},
            timeout=10,
        )
        resp.raise_for_status()
        log.info("Discord notification sent: %r", content)
        return True
    except requests.RequestException as exc:
        log.error("Failed to send Discord notification: %s", exc)
        return False


def run_script(script_path: str) -> ScriptResult:
    """
    Execute a sub-script and parse its stdout as a ScriptResult JSON payload.
    Sub-scripts must exit 0 and write a valid ScriptResult JSON to stdout.
    Any stderr output is captured and included in a failure result.
    """
    path = Path(script_path)

    if not path.exists():
        log.warning("Sub-script not found, skipping: %s", script_path)
        return ScriptResult.failure(f"Script not found: {script_path}")

    log.info("Running sub-script: %s", script_path)

    try:
        proc = subprocess.run(
            [sys.executable, str(path)] if path.suffix == ".py" else [str(path)],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        log.error("Sub-script timed out: %s", script_path)
        return ScriptResult.failure(f"Script timed out after 120 s: {script_path}")
    except OSError as exc:
        log.error("Could not execute sub-script %s: %s", script_path, exc)
        return ScriptResult.failure(f"Execution error for {script_path}: {exc}")

    if proc.returncode != 0:
        stderr = proc.stderr.strip()
        log.error(
            "Sub-script %s exited with code %d. stderr: %s",
            script_path,
            proc.returncode,
            stderr or "(empty)",
        )
        return ScriptResult.failure(
            f"Script exited with code {proc.returncode}: {stderr or '(no stderr)'}"
        )

    stdout = proc.stdout.strip()

    if not stdout:
        log.info("Sub-script %s returned no output (no change).", script_path)
        return ScriptResult.none()

    try:
        result = ScriptResult.from_json(stdout)
        log.info(
            "Sub-script %s returned status=%s, %d message(s).",
            script_path,
            result.status.value,
            len(result.messages),
        )
        return result
    except (json.JSONDecodeError, ValueError) as exc:
        log.error("Sub-script %s produced invalid JSON: %s", script_path, exc)
        return ScriptResult.failure(f"Invalid JSON output from {script_path}: {exc}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    log.info("=" * 60)
    log.info("GW2 Build Checker started")

    webhook_url, script_paths = load_env()

    if not webhook_url:
        log.warning("DISCORD_WEBHOOK_URL is not set in .env — notifications will be skipped.")

    # ------------------------------------------------------------------
    # 1. Fetch current build
    # ------------------------------------------------------------------
    try:
        current_build = fetch_build_number()
        log.info("Current GW2 build: %d", current_build)
    except requests.RequestException as exc:
        log.error("Failed to fetch build number from API: %s", exc)
        sys.exit(1)

    # ------------------------------------------------------------------
    # 2. Compare with stored build
    # ------------------------------------------------------------------
    stored_build = load_stored_build()

    if stored_build is None:
        log.info("No stored build found. Saving build %d as baseline — no notifications sent.", current_build)
        save_build_number(current_build)
        log.info("GW2 Build Checker finished (baseline established).")
        return

    if current_build == stored_build:
        log.info("Build is unchanged (%d). Nothing to do.", current_build)
        log.info("GW2 Build Checker finished (no new build).")
        return

    # ------------------------------------------------------------------
    # 3. New build detected
    # ------------------------------------------------------------------
    log.info("NEW BUILD DETECTED: %d → %d", stored_build, current_build)
    save_build_number(current_build)

    # ------------------------------------------------------------------
    # 4. Send primary Discord notification
    # ------------------------------------------------------------------
    primary_message = (
        f"🆕 **New GW2 Build Detected!**\n"
        f"Previous build: `{stored_build}`\n"
        f"New build: `{current_build}`"
    )

    if webhook_url:
        success = send_discord_message(webhook_url, primary_message)
        if success:
            log.info("Primary Discord notification sent successfully.")
        else:
            log.error("Primary Discord notification FAILED.")
    else:
        log.warning("Skipping primary Discord notification (no webhook configured).")

    # ------------------------------------------------------------------
    # 5. Run sub-scripts
    # ------------------------------------------------------------------
    if not script_paths:
        log.info("No sub-scripts configured.")
    else:
        log.info("Running %d sub-script(s)...", len(script_paths))

    for script_path in script_paths:
        result = run_script(script_path)

        match result.status:
            case ScriptStatus.NONE:
                log.info("[%s] No changes to report.", script_path)

            case ScriptStatus.REPORT:
                log.info("[%s] Reporting %d message(s) to Discord.", script_path, len(result.messages))
                for i, message in enumerate(result.messages, 1):
                    if webhook_url:
                        ok = send_discord_message(webhook_url, message)
                        if ok:
                            log.info("[%s] Message %d/%d sent.", script_path, i, len(result.messages))
                        else:
                            log.error("[%s] Message %d/%d FAILED to send.", script_path, i, len(result.messages))
                    else:
                        log.warning("[%s] Message %d/%d not sent (no webhook).", script_path, i, len(result.messages))

            case ScriptStatus.FAILURE:
                log.error("[%s] Script reported a failure: %s", script_path, result.error)
                if webhook_url:
                    failure_msg = f"⚠️ Sub-script `{Path(script_path).name}` reported a failure:\n```\n{result.error}\n```"
                    ok = send_discord_message(webhook_url, failure_msg)
                    if not ok:
                        log.error("[%s] Additionally, failed to send failure notification to Discord.", script_path)

    log.info("GW2 Build Checker finished.")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
