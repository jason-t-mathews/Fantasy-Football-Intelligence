import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_FOLDER = PROJECT_ROOT / "scripts"

PLAYER_RAW_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "reference"
    / "nfl_players.json"
)

PLAYER_PROCESSED_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "reference"
    / "nfl_players.csv"
)

PLAYER_REFRESH_HOURS = 24


def run_script(script_name):
    """Run another Python script using this project's Python environment."""
    script_path = SCRIPTS_FOLDER / script_name

    print("\n" + "=" * 80)
    print(f"RUNNING: {script_name}")
    print("=" * 80)

    subprocess.run(
        [sys.executable, str(script_path)],
        check=True,
        cwd=PROJECT_ROOT,
    )


def file_age_hours(file_path):
    """Return the age of a file in hours."""
    if not file_path.exists():
        return None

    age_seconds = time.time() - file_path.stat().st_mtime
    return age_seconds / 3600


def player_reference_needs_refresh():
    """Determine whether the Sleeper NFL player database should be refreshed."""
    age_hours = file_age_hours(PLAYER_RAW_FILE)

    if age_hours is None:
        print("\nNFL player database not found.")
        return True

    print(f"\nNFL player database age: {age_hours:.1f} hours")

    if age_hours >= PLAYER_REFRESH_HOURS:
        print("NFL player database is due for refresh.")
        return True

    print("NFL player database is current.")
    return False


def processed_player_reference_needs_rebuild():
    """Determine whether the processed player CSV needs to be rebuilt."""
    if not PLAYER_PROCESSED_FILE.exists():
        return True

    if not PLAYER_RAW_FILE.exists():
        return False

    return (
        PLAYER_RAW_FILE.stat().st_mtime
        > PLAYER_PROCESSED_FILE.stat().st_mtime
    )


def main():
    start_time = time.time()

    print("\n" + "#" * 80)
    print("FANTASY FOOTBALL INTELLIGENCE SYSTEM")
    print("FULL UPDATE")
    print("#" * 80)

    print(
        "Started:",
        datetime.now().strftime("%Y-%m-%d %I:%M:%S %p"),
    )

    try:
        # Step 1: Always refresh current league data.
        run_script("pull_primary_league.py")

        # Step 2: Refresh NFL player data only when needed.
        if player_reference_needs_refresh():
            run_script("pull_nfl_players.py")
            run_script("build_player_reference.py")

        elif processed_player_reference_needs_rebuild():
            print(
                "\nRaw player data is newer than the processed "
                "player reference."
            )
            run_script("build_player_reference.py")

        else:
            print("\nSkipping NFL player reference rebuild.")

        # Step 3: Rebuild league-level processed outputs.
        run_script("build_roster_summary.py")
        run_script("build_keeper_summary.py")
        run_script("build_keeper_cost_summary.py")
        run_script("build_draft_board.py")
        run_script("build_available_player_pool.py")
        run_script("build_draft_pick_context.py")

    except subprocess.CalledProcessError as error:
        print("\n" + "!" * 80)
        print("UPDATE FAILED")
        print("!" * 80)
        print(f"Script exited with code: {error.returncode}")
        print("\nThe pipeline stopped to prevent later steps from using bad data.")
        sys.exit(error.returncode)

    elapsed_seconds = time.time() - start_time

    print("\n" + "#" * 80)
    print("UPDATE COMPLETE")
    print("#" * 80)

    print(
        "Finished:",
        datetime.now().strftime("%Y-%m-%d %I:%M:%S %p"),
    )

    print(f"Total runtime: {elapsed_seconds:.1f} seconds")


if __name__ == "__main__":
    main()