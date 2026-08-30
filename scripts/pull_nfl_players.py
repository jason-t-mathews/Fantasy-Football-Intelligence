import json
from pathlib import Path

import requests


BASE_URL = "https://api.sleeper.app/v1"

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "reference"
    / "nfl_players.json"
)


def get_all_nfl_players():
    """Download the complete Sleeper NFL player map."""
    url = f"{BASE_URL}/players/nfl"

    print("Downloading Sleeper NFL player database...")

    response = requests.get(url, timeout=60)
    response.raise_for_status()

    return response.json()


def save_json(data, file_path):
    """Save JSON data to disk."""
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def main():
    players = get_all_nfl_players()

    save_json(players, OUTPUT_FILE)

    print(f"Players downloaded: {len(players):,}")
    print("Saved player database:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()