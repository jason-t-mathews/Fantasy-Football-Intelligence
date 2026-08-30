import json
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "config.json"


def load_json(file_path):
    """Load JSON data from a file."""
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def clean_value(value):
    """Return a clean display value for CSV output."""
    if pd.isna(value):
        return ""

    return value


def main():
    config = load_json(CONFIG_FILE)

    season = config["current_season"]
    league_id = config["primary_league"]["league_id"]
    league_name = config["primary_league"]["name"]
    sleeper_user_id = str(config["sleeper"]["user_id"])

    processed_folder = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / season
        / league_id
    )

    draft_picks_file = processed_folder / "draft_picks.csv"
    available_pool_file = processed_folder / "available_player_pool.csv"
    roster_file = processed_folder / "roster_summary.csv"

    # ------------------------------------------------------------
    # Confirm required files exist.
    # ------------------------------------------------------------
    for file_path in [
        draft_picks_file,
        available_pool_file,
        roster_file,
    ]:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Required file not found:\n{file_path}"
            )

    # ------------------------------------------------------------
    # Load data.
    # ------------------------------------------------------------
    draft_df = pd.read_csv(draft_picks_file)
    available_df = pd.read_csv(available_pool_file)
    roster_df = pd.read_csv(
        roster_file,
        dtype={"user_id": str},
    )

    print(f"\n{league_name} - {season}")
    print("=" * 80)
    print("Building draft-pick context...")

    # ------------------------------------------------------------
    # Identify the user's roster.
    # ------------------------------------------------------------
    user_rows = roster_df[
        roster_df["user_id"] == sleeper_user_id
    ]

    if len(user_rows) != 1:
        raise ValueError(
            "Could not uniquely identify the configured "
            "Sleeper user in roster_summary.csv."
        )

    user_row = user_rows.iloc[0]

    user_manager = user_row["manager"]
    user_draft_slot = int(user_row["draft_slot"])

    print(f"Manager:             {user_manager}")
    print(f"Draft slot:          {user_draft_slot}")

    # ------------------------------------------------------------
    # Make sure draft picks are in actual chronological order.
    # ------------------------------------------------------------
    draft_df = draft_df.sort_values(
        by="overall_pick"
    ).reset_index(drop=True)

    # Only OPEN picks remove players from the available pool.
    open_df = draft_df[
        draft_df["pick_type"] == "OPEN"
    ].copy()

    open_df = open_df.reset_index(drop=True)

    # Number the actual selections from the available pool.
    open_df["open_selection_number"] = (
        open_df.index + 1
    )

    open_df["available_players_gone_before"] = (
        open_df["open_selection_number"] - 1
    )

    # ------------------------------------------------------------
    # Build ADP baseline context for each OPEN pick.
    #
    # Example:
    # If a pick is the 4th OPEN selection, the mechanical
    # Sleeper-ADP baseline is the 4th player in the available pool.
    # ------------------------------------------------------------
    if datetime.now() >= datetime(2026, 9, 1, 20, 0, 0):
        context_status = (
            "FINAL - Sleeper keeper deadline has passed."
        )
    else:
        context_status = (
            "PROVISIONAL - Sleeper keepers may change until "
            "2026-09-01 20:00 ET."
        )

    context_rows = []

    window_size = 3

    for _, pick in open_df.iterrows():
        open_selection_number = int(
            pick["open_selection_number"]
        )

        pool_index = open_selection_number - 1

        baseline_player = ""
        baseline_position = ""
        baseline_team = ""
        baseline_sleeper_adp = ""
        baseline_fantasypros_rank = ""

        if pool_index < len(available_df):
            baseline = available_df.iloc[pool_index]

            baseline_player = clean_value(
                baseline["player_name"]
            )
            baseline_position = clean_value(
                baseline["position"]
            )
            baseline_team = clean_value(
                baseline["nfl_team"]
            )
            baseline_sleeper_adp = clean_value(
                baseline["Sleeper"]
            )
            baseline_fantasypros_rank = clean_value(
                baseline["Rank"]
            )

        # Build a small nearby-player window:
        # 3 players before baseline through 3 after baseline.
        window_start = max(
            0,
            pool_index - window_size,
        )

        window_end = min(
            len(available_df),
            pool_index + window_size + 1,
        )

        nearby_players = []

        for nearby_index in range(
            window_start,
            window_end,
        ):
            player = available_df.iloc[
                nearby_index
            ]

            pool_order = nearby_index + 1

            nearby_players.append(
                f"{pool_order}: "
                f"{player['player_name']} "
                f"({player['position']}-{player['nfl_team']}, "
                f"Sleeper {player['Sleeper']})"
            )

        context_rows.append(
            {
                "overall_pick": int(
                    pick["overall_pick"]
                ),
                "exact_pick": pick["exact_pick"],
                "round": int(pick["round"]),
                "draft_slot": int(
                    pick["draft_slot"]
                ),
                "manager": pick["manager"],
                "team_name": pick["team_name"],
                "open_selection_number": (
                    open_selection_number
                ),
                "available_players_gone_before": int(
                    pick[
                        "available_players_gone_before"
                    ]
                ),
                "baseline_pool_order": (
                    open_selection_number
                ),
                "baseline_player": baseline_player,
                "baseline_position": (
                    baseline_position
                ),
                "baseline_nfl_team": (
                    baseline_team
                ),
                "baseline_sleeper_adp": (
                    baseline_sleeper_adp
                ),
                "baseline_fantasypros_rank": (
                    baseline_fantasypros_rank
                ),
                "nearby_player_window": " | ".join(
                    nearby_players
                ),
                "context_status": context_status,
                    
            }
        )

    context_df = pd.DataFrame(context_rows)

    # ------------------------------------------------------------
    # Create a user-only view.
    # ------------------------------------------------------------
    user_context_df = context_df[
        context_df["draft_slot"] == user_draft_slot
    ].copy()

    # ------------------------------------------------------------
    # Validation.
    # ------------------------------------------------------------
    expected_open_picks = (
        draft_df["pick_type"] == "OPEN"
    ).sum()

    if len(context_df) != expected_open_picks:
        raise ValueError(
            f"Expected {expected_open_picks} open picks, "
            f"but generated {len(context_df)} context rows."
        )

    if user_context_df.empty:
        raise ValueError(
            "No OPEN draft selections found for the "
            "configured Sleeper user."
        )

    print(f"Open picks analyzed: {len(context_df)}")
    print(
        f"{user_manager} open picks: "
        f"{len(user_context_df)}"
    )
    print("Validation:          PASSED")

    # ------------------------------------------------------------
    # Save outputs.
    # ------------------------------------------------------------
    all_output = (
        processed_folder
        / "draft_pick_context.csv"
    )

    user_output = (
        processed_folder
        / "my_draft_pick_context.csv"
    )

    context_df.to_csv(
        all_output,
        index=False,
        encoding="utf-8-sig",
    )

    user_context_df.to_csv(
        user_output,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nSaved:")
    print(all_output)
    print(user_output)

    # ------------------------------------------------------------
    # Display the user's pick context.
    # ------------------------------------------------------------
    print(
        f"\n{user_manager} Draft Pick Context:\n"
    )

    display_columns = [
        "exact_pick",
        "overall_pick",
        "open_selection_number",
        "available_players_gone_before",
        "baseline_player",
        "baseline_position",
        "baseline_nfl_team",
        "baseline_sleeper_adp",
    ]

    print(
        user_context_df[
            display_columns
        ].to_string(index=False)
    )

    print(
        "\nIMPORTANT: Baseline player is not a draft "
        "recommendation. It only shows where the available "
        "player pool would approximately reach if earlier "
        "OPEN selections followed Sleeper ADP."
    )

    print(f"\nSTATUS: {context_status}")


if __name__ == "__main__":
    main()