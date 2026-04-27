#!/usr/bin/env python3
"""
example_sub_script.py
---------------------
An example sub-script for the GW2 Build Checker.

This script is run automatically by check_build.py whenever a new
GW2 build is detected. It must:

  1. Do its work.
  2. Print a ScriptResult JSON payload to stdout.
  3. Exit 0 (even on handled failures — use ScriptResult.failure() instead).

The main checker reads stdout and acts on the result.
"""

import sys
from pathlib import Path

# Allow running from any working directory
sys.path.insert(0, str(Path(__file__).parent))

from script_result import ScriptResult


def main() -> None:
    # ----------------------------------------------------------------
    # Replace the body of this function with your actual logic.
    # The three cases below show every possible outcome.
    # ----------------------------------------------------------------

    # --- CASE 1: Nothing changed, nothing to report ---
    # Use this when your check passes but there is no news for Discord.
    # Returning an empty stdout also works, but being explicit is clearer.
    #
    # print(ScriptResult.none().to_json())
    # sys.exit(0)

    # --- CASE 2: Something worth reporting ---
    # Each string in the list becomes a separate Discord message.
    # Supports Discord markdown.
    #
    result = ScriptResult.report(
        messages=[
            "📦 **Example Sub-Script**: This is a sample report message.",
            "You can send multiple messages — each one posts separately to Discord.",
        ],
        metadata={"source": "example_sub_script", "note": "This is demo output"},
    )
    print(result.to_json())
    sys.exit(0)

    # --- CASE 3: A handled failure ---
    # Use this for errors you catch and want to report gracefully.
    # The main checker will forward the error to Discord as a warning.
    #
    # result = ScriptResult.failure(
    #     error="Could not reach the trading post API after 3 retries.",
    #     metadata={"last_attempt": "2025-01-01T12:00:00"},
    # )
    # print(result.to_json())
    # sys.exit(0)


if __name__ == "__main__":
    main()
