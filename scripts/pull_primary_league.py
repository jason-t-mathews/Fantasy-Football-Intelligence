import json
from pathlib import Path

import requests


BASE_URL = "https://api.sleeper.app/v1"

# Find the main project folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Location of our project configuration file.
CONFIG_FILE = PROJECT_ROOT / "config.json"


def load_config():
    """Load project settings from config.json."""
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def get_sleeper_data(endpoint):
    """Request JSON data from the Sleeper API."""
    url = f"{BASE_URL}{endpoint}"

    response = requests.get(url, timeout=30)
    response.raise_for_status()

    return response.json()


def save_json(data, file_path):
    """Save API data as formatted JSON."""
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def main():
    # Load our settings.
    config = load_config()

    season = config["current_season"]
    league = config["primary_league"]

    league_name = league["name"]
    league_id = league["league_id"]

    print(f"\nDownloading Sleeper data for {league_name}...")
    print(f"Season:    {season}")
    print(f"League ID: {league_id}\n")

    # Folder where the original Sleeper responses will be stored.
    output_folder = (
        PROJECT_ROOT
        / "data"
        / "raw"
        / season
        / league_id
    )

    endpoints = {
        "league": f"/league/{league_id}",
        "users": f"/league/{league_id}/users",
        "rosters": f"/league/{league_id}/rosters",
        "drafts": f"/league/{league_id}/drafts",
        "traded_picks": f"/league/{league_id}/traded_picks",
    }

    for file_name, endpoint in endpoints.items():
        print(f"Downloading {file_name}...")

        data = get_sleeper_data(endpoint)

        file_path = output_folder / f"{file_name}.json"
        save_json(data, file_path)

        print(f"Saved: {file_path}")

    print("\nDownload complete.")


if __name__ == "__main__":
    main()