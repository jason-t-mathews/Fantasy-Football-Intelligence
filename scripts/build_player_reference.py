import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "reference"
    / "nfl_players.json"
)

OUTPUT_FOLDER = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "reference"
)

OUTPUT_FILE = OUTPUT_FOLDER / "nfl_players.csv"


def load_players():
    """Load the raw Sleeper NFL player database."""
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    print("Loading raw Sleeper player database...")

    players = load_players()

    player_rows = []

    for player_id, player in players.items():
        fantasy_positions = player.get("fantasy_positions") or []

        player_rows.append(
            {
                "player_id": player_id,
                "full_name": player.get("full_name"),
                "first_name": player.get("first_name"),
                "last_name": player.get("last_name"),
                "position": player.get("position"),
                "fantasy_positions": ", ".join(fantasy_positions),
                "team": player.get("team"),
                "status": player.get("status"),
                "injury_status": player.get("injury_status"),
                "age": player.get("age"),
                "years_exp": player.get("years_exp"),
                "number": player.get("number"),
            }
        )

    players_df = pd.DataFrame(player_rows)

    # Sort active/current players first, then alphabetically by name.
    players_df = players_df.sort_values(
        by=["full_name", "player_id"],
        na_position="last",
    )

    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    players_df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig",
    )

    print(f"Raw player records:       {len(players):,}")
    print(f"Processed player records: {len(players_df):,}")
    print("\nSaved processed player reference:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()