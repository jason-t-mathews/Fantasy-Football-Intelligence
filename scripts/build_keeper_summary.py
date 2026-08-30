import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "config.json"


def load_json(file_path):
    """Load JSON data from a file."""
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    # Load project configuration.
    config = load_json(CONFIG_FILE)

    season = config["current_season"]
    league_id = config["primary_league"]["league_id"]
    league_name = config["primary_league"]["name"]

    raw_folder = PROJECT_ROOT / "data" / "raw" / season / league_id
    processed_folder = PROJECT_ROOT / "data" / "processed" / season / league_id

    player_reference_file = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "reference"
        / "nfl_players.csv"
    )

    processed_folder.mkdir(parents=True, exist_ok=True)

    # Load source data.
    users = load_json(raw_folder / "users.json")
    rosters = load_json(raw_folder / "rosters.json")
    drafts = load_json(raw_folder / "drafts.json")

    players_df = pd.read_csv(
        player_reference_file,
        dtype={"player_id": str},
    )

    # Build user lookup.
    user_lookup = {}

    for user in users:
        metadata = user.get("metadata") or {}

        user_lookup[user["user_id"]] = {
            "manager": user["display_name"],
            "team_name": metadata.get("team_name", user["display_name"]),
        }

    # Build draft-slot lookup.
    draft = drafts[0]
    draft_order = draft.get("draft_order") or {}

    # Convert player reference into a dictionary keyed by player_id.
    player_lookup = players_df.set_index("player_id").to_dict("index")

    keeper_rows = []

    for roster in rosters:
        owner_id = roster["owner_id"]
        roster_id = roster["roster_id"]
        keepers = roster.get("keepers") or []

        user_info = user_lookup.get(
            owner_id,
            {
                "manager": "UNKNOWN",
                "team_name": "UNKNOWN",
            },
        )

        draft_slot = draft_order.get(owner_id)

        for keeper_id in keepers:
            player = player_lookup.get(keeper_id, {})

            keeper_rows.append(
                {
                    "draft_slot": draft_slot,
                    "roster_id": roster_id,
                    "manager": user_info["manager"],
                    "team_name": user_info["team_name"],
                    "keeper_id": keeper_id,
                    "player_name": player.get("full_name"),
                    "position": player.get("position"),
                    "nfl_team": player.get("team"),
                    "status": player.get("status"),
                    "injury_status": player.get("injury_status"),
                }
            )

    keeper_df = pd.DataFrame(keeper_rows)

    if keeper_df.empty:
        print("\nNo keepers found.")
        return

    keeper_df = keeper_df.sort_values(
        by=["draft_slot", "manager", "player_name"],
        na_position="last",
    )

    # Validation.
    total_rosters = len(rosters)
    total_keepers = len(keeper_df)

    rosters_with_keepers = keeper_df["roster_id"].nunique()

    print(f"\n{league_name} - {season}")
    print("=" * 80)
    print(f"Total rosters:          {total_rosters}")
    print(f"Rosters with keepers:   {rosters_with_keepers}")
    print(f"Total keepers selected: {total_keepers}")

    missing_players = keeper_df[keeper_df["player_name"].isna()]

    if not missing_players.empty:
        print("\nWARNING: Some keeper IDs were not found in the player reference:")
        for _, row in missing_players.iterrows():
            print(
                f"  - Manager: {row['manager']} | "
                f"Keeper ID: {row['keeper_id']}"
            )
    else:
        print("Validation:              All keeper IDs matched players.")

    # Display clean keeper table.
    display_columns = [
        "draft_slot",
        "manager",
        "team_name",
        "player_name",
        "position",
        "nfl_team",
        "keeper_id",
    ]

    print("\nKeeper Summary:\n")
    print(
        keeper_df[display_columns].to_string(
            index=False
        )
    )

    # Save processed CSV.
    output_file = processed_folder / "keeper_summary.csv"

    keeper_df.to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nSaved processed file:")
    print(output_file)


if __name__ == "__main__":
    main()