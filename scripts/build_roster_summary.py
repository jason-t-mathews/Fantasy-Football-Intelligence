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

    processed_folder.mkdir(parents=True, exist_ok=True)

    # Load the raw Sleeper API files.
    users = load_json(raw_folder / "users.json")
    rosters = load_json(raw_folder / "rosters.json")
    drafts = load_json(raw_folder / "drafts.json")

    # Convert user data into a lookup table.
    user_rows = []

    for user in users:
        metadata = user.get("metadata") or {}

        user_rows.append(
            {
                "user_id": user["user_id"],
                "manager": user["display_name"],
                "team_name": metadata.get("team_name", user["display_name"]),
            }
        )

    users_df = pd.DataFrame(user_rows)

    # Convert roster data into a clean table.
    roster_rows = []

    for roster in rosters:
        keepers = roster.get("keepers") or []
        settings = roster.get("settings") or {}

        roster_rows.append(
            {
                "roster_id": roster["roster_id"],
                "user_id": roster["owner_id"],
                "keeper_count": len(keepers),
                "keeper_ids": ", ".join(keepers),
                "player_count": len(roster.get("players") or []),
                "waiver_position": settings.get("waiver_position"),
                "waiver_budget_used": settings.get("waiver_budget_used"),
            }
        )

    rosters_df = pd.DataFrame(roster_rows)

    # Extract draft order.
    draft = drafts[0]
    draft_order = draft.get("draft_order") or {}

    draft_rows = []

    for user_id, draft_slot in draft_order.items():
        draft_rows.append(
            {
                "user_id": user_id,
                "draft_slot": draft_slot,
            }
        )

    draft_df = pd.DataFrame(draft_rows)

    # Join roster data to manager data.
    summary_df = rosters_df.merge(
        users_df,
        on="user_id",
        how="left",
    )

    # Join the draft order.
    summary_df = summary_df.merge(
        draft_df,
        on="user_id",
        how="left",
    )

    # Arrange columns into a more useful order.
    summary_df = summary_df[
        [
            "roster_id",
            "draft_slot",
            "manager",
            "team_name",
            "user_id",
            "keeper_count",
            "keeper_ids",
            "player_count",
            "waiver_position",
            "waiver_budget_used",
        ]
    ]

    # Sort by draft order.
    summary_df = summary_df.sort_values(
        by=["draft_slot", "roster_id"],
        na_position="last",
    )

    # Validate the data.
    roster_count = len(rosters_df)
    draft_slot_count = len(draft_df)

    print(f"\n{league_name} - {season}")
    print("=" * 70)
    print(f"Rosters found:     {roster_count}")
    print(f"Draft slots found: {draft_slot_count}")

    if roster_count != draft_slot_count:
        print("\nWARNING: Roster count and draft-slot count do not match.")

    missing_draft_slots = summary_df[summary_df["draft_slot"].isna()]

    if not missing_draft_slots.empty:
        print("\nWARNING: Managers missing a draft slot:")

        for _, row in missing_draft_slots.iterrows():
            print(f"  - {row['manager']}")
    else:
        print("Validation:         All rosters have a draft slot.")

    # Display the completed table in the terminal.
    print("\nRoster Summary:\n")
    print(summary_df.to_string(index=False))

    # Save the clean table.
    output_file = processed_folder / "roster_summary.csv"

    summary_df.to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig",
    )

    print(f"\nSaved processed file:")
    print(output_file)


if __name__ == "__main__":
    main()