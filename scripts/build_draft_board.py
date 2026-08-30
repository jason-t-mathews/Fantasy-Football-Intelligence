import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "config.json"


def load_json(file_path):
    """Load JSON data from a file."""
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def is_ascending_round(round_number):
    """
    Return True when draft slots pick 1 -> 10.

    Gridiron Melee uses a 10-team snake draft with
    third-round reversal:

    Round 1:  1 -> 10
    Round 2: 10 -> 1
    Round 3: 10 -> 1
    Round 4:  1 -> 10
    Round 5: 10 -> 1
    ...then continues alternating.
    """
    if round_number == 1:
        return True

    if round_number in (2, 3):
        return False

    return round_number % 2 == 0


def pick_in_round(round_number, draft_slot, team_count):
    """Convert a draft slot into its pick number within the round."""
    if is_ascending_round(round_number):
        return draft_slot

    return team_count + 1 - draft_slot


def main():
    config = load_json(CONFIG_FILE)

    season = config["current_season"]
    league_id = config["primary_league"]["league_id"]
    league_name = config["primary_league"]["name"]

    raw_folder = (
        PROJECT_ROOT
        / "data"
        / "raw"
        / season
        / league_id
    )

    processed_folder = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / season
        / league_id
    )

    # Load current processed league information.
    roster_file = processed_folder / "roster_summary.csv"
    keeper_cost_file = processed_folder / "keeper_cost_summary.csv"

    roster_df = pd.read_csv(roster_file)
    keeper_df = pd.read_csv(keeper_cost_file)

    # Read the Sleeper draft configuration so we do not hard-code
    # the number of rounds or teams.
    drafts = load_json(raw_folder / "drafts.json")

    if not drafts:
        raise ValueError("No Sleeper draft data found.")

    draft = drafts[0]

    total_rounds = int(draft["settings"]["rounds"])
    team_count = int(draft["settings"]["teams"])

    print(f"\n{league_name} - {season}")
    print("=" * 80)
    print(f"Teams:              {team_count}")
    print(f"Draft rounds:       {total_rounds}")
    print("Draft format:       Snake with third-round reversal")
    print(f"Current keepers:    {len(keeper_df)}")

    # Validate roster/draft-slot information.
    roster_df["draft_slot"] = roster_df["draft_slot"].astype(int)

    if roster_df["draft_slot"].duplicated().any():
        raise ValueError("Duplicate draft slots found in roster_summary.csv.")

    if len(roster_df) != team_count:
        raise ValueError(
            f"Expected {team_count} teams, "
            f"but roster_summary.csv contains {len(roster_df)}."
        )

    # Build lookup table by draft slot.
    roster_lookup = (
        roster_df
        .set_index("draft_slot")
        [["manager", "team_name"]]
        .to_dict("index")
    )

    # Validate keeper costs.
    keeper_df["draft_slot"] = keeper_df["draft_slot"].astype(int)
    keeper_df["final_keeper_round"] = (
        keeper_df["final_keeper_round"].astype(int)
    )

    # Recalculate each keeper's exact draft pick instead of trusting
    # the text value already stored in the CSV.
    keeper_pick_lookup = {}

    for _, keeper in keeper_df.iterrows():
        round_number = int(keeper["final_keeper_round"])
        draft_slot = int(keeper["draft_slot"])

        round_pick = pick_in_round(
            round_number,
            draft_slot,
            team_count,
        )

        exact_pick = f"{round_number}.{round_pick:02d}"

        if exact_pick in keeper_pick_lookup:
            existing = keeper_pick_lookup[exact_pick]

            raise ValueError(
                f"Keeper conflict: {exact_pick} is assigned to both "
                f"{existing['player_name']} and "
                f"{keeper['player_name']}."
            )

        keeper_pick_lookup[exact_pick] = keeper

    # Build one row for every draft selection.
    draft_rows = []

    overall_pick = 0

    for round_number in range(1, total_rounds + 1):

        if is_ascending_round(round_number):
            slot_order = range(1, team_count + 1)
        else:
            slot_order = range(team_count, 0, -1)

        for draft_slot in slot_order:
            overall_pick += 1

            round_pick = pick_in_round(
                round_number,
                draft_slot,
                team_count,
            )

            exact_pick = f"{round_number}.{round_pick:02d}"

            roster = roster_lookup[draft_slot]

            keeper = keeper_pick_lookup.get(exact_pick)

            if keeper is not None:
                pick_type = "KEEPER"
                player_name = keeper["player_name"]
                position = keeper["position"]
                nfl_team = keeper["nfl_team"]

                display_value = (
                    f"{exact_pick} | KEEPER: "
                    f"{player_name} ({position}-{nfl_team})"
                )
            else:
                pick_type = "OPEN"
                player_name = ""
                position = ""
                nfl_team = ""

                display_value = f"{exact_pick} | OPEN"

            draft_rows.append(
                {
                    "overall_pick": overall_pick,
                    "round": round_number,
                    "pick_in_round": round_pick,
                    "exact_pick": exact_pick,
                    "draft_slot": draft_slot,
                    "manager": roster["manager"],
                    "team_name": roster["team_name"],
                    "pick_type": pick_type,
                    "player_name": player_name,
                    "position": position,
                    "nfl_team": nfl_team,
                    "display_value": display_value,
                }
            )

    picks_df = pd.DataFrame(draft_rows)

    # ------------------------------------------------------------
    # Create a wide draft-board view.
    # Columns remain in draft-slot order 1 through 10.
    # ------------------------------------------------------------
    board_rows = []

    for round_number in range(1, total_rounds + 1):
        board_row = {
            "round": round_number,
        }

        round_df = picks_df[
            picks_df["round"] == round_number
        ]

        for draft_slot in range(1, team_count + 1):
            pick = round_df[
                round_df["draft_slot"] == draft_slot
            ].iloc[0]

            manager = roster_lookup[draft_slot]["manager"]

            column_name = (
                f"Slot {draft_slot} - {manager}"
            )

            board_row[column_name] = pick["display_value"]

        board_rows.append(board_row)

    board_df = pd.DataFrame(board_rows)

    # ------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------
    expected_picks = total_rounds * team_count
    actual_picks = len(picks_df)

    if actual_picks != expected_picks:
        raise ValueError(
            f"Expected {expected_picks} draft picks, "
            f"but generated {actual_picks}."
        )

    keeper_count_on_board = (
        picks_df["pick_type"] == "KEEPER"
    ).sum()

    if keeper_count_on_board != len(keeper_df):
        raise ValueError(
            f"Keeper mismatch: keeper_cost_summary.csv contains "
            f"{len(keeper_df)} keepers, but the draft board contains "
            f"{keeper_count_on_board}."
        )

    print(f"Draft picks created: {actual_picks}")
    print(f"Keepers inserted:    {keeper_count_on_board}")
    print(
        f"Open selections:     "
        f"{actual_picks - keeper_count_on_board}"
    )
    print("Validation:           PASSED")

    # ------------------------------------------------------------
    # Save outputs
    # ------------------------------------------------------------
    picks_output = processed_folder / "draft_picks.csv"
    board_output = processed_folder / "draft_board.csv"

    picks_df.to_csv(
        picks_output,
        index=False,
        encoding="utf-8-sig",
    )

    board_df.to_csv(
        board_output,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nSaved:")
    print(picks_output)
    print(board_output)

    # Show the first three rounds because that is where
    # third-round reversal is easiest to verify.
    print("\nFirst Three Rounds:\n")

    first_three = picks_df[
        picks_df["round"] <= 3
    ][
        [
            "overall_pick",
            "exact_pick",
            "draft_slot",
            "manager",
            "pick_type",
            "player_name",
        ]
    ]

    print(first_three.to_string(index=False))


if __name__ == "__main__":
    main()