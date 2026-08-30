import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "config.json"

ADP_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "reference"
    / "adp"
    / "FantasyPros_2026_Overall_ADP_Rankings_30Aug2026.csv"
)

KEEPER_LOCK_DEADLINE = datetime(
    2026,
    9,
    1,
    20,
    0,
    0,
)


def load_json(file_path):
    """Load JSON data from a file."""
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_name(name):
    """
    Create a comparison-friendly player name.

    Examples:
    James Cook III -> james cook
    Kenneth Walker III -> kenneth walker
    D.J. Moore -> dj moore
    Ja'Marr Chase -> jamarr chase
    """
    if pd.isna(name):
        return ""

    value = str(name).strip().lower()

    value = value.replace("’", "'")

    value = re.sub(
        r"[.\-']",
        "",
        value,
    )

    value = re.sub(
        r"\s+(jr|sr|ii|iii|iv|v)$",
        "",
        value,
        flags=re.IGNORECASE,
    )

    value = re.sub(
        r"\s+",
        " ",
        value,
    ).strip()

    return value

def find_reference_matches(
    keeper_name,
    keeper_position,
    keeper_nfl_team,
    reference_df,
):
    """
    Match a Sleeper player to the frozen keeper-cost reference.

    First try the full normalized name.

    If the workbook uses an abbreviated waiver-player name
    such as 'J. Dart' instead of 'Jaxson Dart', fall back to:
    first initial + last name + position + NFL team.
    """
    normalized_keeper = normalize_name(
        keeper_name
    )

    # First choice: exact normalized-name match.
    exact_matches = reference_df[
        reference_df["normalized_name"]
        == normalized_keeper
    ]

    if len(exact_matches) == 1:
        return exact_matches

    # Fallback for abbreviated workbook names.
    keeper_parts = normalized_keeper.split()

    if not keeper_parts:
        return exact_matches

    keeper_first_initial = keeper_parts[0][0]
    keeper_last_name = keeper_parts[-1]

    def abbreviated_match(row):
        reference_name = str(
            row["normalized_name"]
        ).split()

        if not reference_name:
            return False

        reference_first_initial = (
            reference_name[0][0]
        )

        reference_last_name = (
            reference_name[-1]
        )

        return (
            reference_first_initial
            == keeper_first_initial
            and reference_last_name
            == keeper_last_name
            and str(row["position"]).upper()
            == str(keeper_position).upper()
            and str(row["nfl_team"]).upper()
            == str(keeper_nfl_team).upper()
        )

    fallback_matches = reference_df[
        reference_df.apply(
            abbreviated_match,
            axis=1,
        )
    ]

    return fallback_matches

def parse_fantasypros_player_name(player_field):
    """
    Extract only the player name from the FantasyPros
    'Player (Bye)' field.
    """
    if pd.isna(player_field):
        return ""

    value = str(player_field).strip()

    match = re.match(
        r"^(.*?)\s{2,}[A-Z]{2,3}\s+\(\d+\)$",
        value,
    )

    if match:
        return match.group(1).strip()

    return value


def is_ascending_round(round_number):
    """
    Gridiron Melee third-round reversal.

    Round 1:  slots 1 -> 10
    Round 2: slots 10 -> 1
    Round 3: slots 10 -> 1
    Round 4:  slots 1 -> 10
    Then alternate normally.
    """
    if round_number == 1:
        return True

    if round_number in (2, 3):
        return False

    return round_number % 2 == 0


def pick_in_round(round_number, draft_slot, team_count):
    """Calculate pick number within the round."""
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

    keeper_summary_file = (
        processed_folder
        / "keeper_summary.csv"
    )

    keeper_reference_file = (
        processed_folder
        / "keeper_cost_reference.csv"
    )

    drafts_file = (
        raw_folder
        / "drafts.json"
    )

    required_files = [
        keeper_summary_file,
        keeper_reference_file,
        drafts_file,
        ADP_FILE,
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Required file not found:\n{file_path}"
            )

    print(f"\n{league_name} - {season}")
    print("=" * 80)
    print("Building keeper cost summary...")

    # ------------------------------------------------------------
    # Load current Sleeper keeper selections.
    # ------------------------------------------------------------
    selected_df = pd.read_csv(
        keeper_summary_file,
        dtype={"keeper_id": str},
    )

    selected_df["normalized_name"] = (
        selected_df["player_name"]
        .apply(normalize_name)
    )

    print(
        f"Current Sleeper keepers: "
        f"{len(selected_df)}"
    )

    # ------------------------------------------------------------
    # Load frozen keeper-cost reference.
    # ------------------------------------------------------------
    reference_df = pd.read_csv(
        keeper_reference_file
    )

    reference_df["normalized_name"] = (
        reference_df["player_name"]
        .apply(normalize_name)
    )

    # ------------------------------------------------------------
    # Load final frozen Aug. 30 Sleeper ADP.
    #
    # We use Sleeper ADP for same-round conflict resolution,
    # even for players whose keeper cost came from a prior
    # draft or waiver acquisition.
    # ------------------------------------------------------------
    adp_df = pd.read_csv(ADP_FILE)

    required_adp_columns = {
        "Player (Bye)",
        "Sleeper",
    }

    missing_adp_columns = (
        required_adp_columns
        - set(adp_df.columns)
    )

    if missing_adp_columns:
        raise ValueError(
            "ADP file is missing required columns: "
            + ", ".join(
                sorted(missing_adp_columns)
            )
        )

    adp_df["player_name_clean"] = (
        adp_df["Player (Bye)"]
        .apply(parse_fantasypros_player_name)
    )

    adp_df["normalized_name"] = (
        adp_df["player_name_clean"]
        .apply(normalize_name)
    )

    adp_df["Sleeper"] = pd.to_numeric(
        adp_df["Sleeper"],
        errors="coerce",
    )

    # ------------------------------------------------------------
    # Read draft configuration.
    # ------------------------------------------------------------
    drafts = load_json(drafts_file)

    if not drafts:
        raise ValueError(
            "No Sleeper draft data found."
        )

    draft = drafts[0]

    team_count = int(
        draft["settings"]["teams"]
    )

    # ------------------------------------------------------------
    # Join every currently selected keeper to the frozen
    # keeper-cost reference and final Sleeper ADP.
    # ------------------------------------------------------------
    output_rows = []

    for _, keeper in selected_df.iterrows():
        normalized_name = keeper[
            "normalized_name"
        ]

        reference_matches = find_reference_matches(
            keeper["player_name"],
            keeper["position"],
            keeper["nfl_team"],
            reference_df,
        )

        if len(reference_matches) == 0:
            raise ValueError(
                f"No keeper-cost reference found for "
                f"{keeper['player_name']}."
            )

        if len(reference_matches) > 1:
            raise ValueError(
                f"Multiple keeper-cost references found for "
                f"{keeper['player_name']}."
            )

        reference = (
            reference_matches.iloc[0]
        )

        adp_matches = adp_df[
            adp_df["normalized_name"]
            == normalized_name
        ]

        if len(adp_matches) == 0:
            raise ValueError(
                f"No final Sleeper ADP found for "
                f"{keeper['player_name']}."
            )

        if len(adp_matches) > 1:
            raise ValueError(
                f"Multiple final Sleeper ADP matches found for "
                f"{keeper['player_name']}."
            )

        adp_match = adp_matches.iloc[0]

        sleeper_adp = adp_match[
            "Sleeper"
        ]

        # --------------------------------------------
        # Determine the player's BASE keeper round.
        #
        # Transition players use the frozen base round
        # before any selected-pair collision adjustment.
        #
        # All other players use their frozen keeper cost.
        # --------------------------------------------
        transition_base_round = reference[
            "transition_base_round"
        ]

        if pd.notna(transition_base_round):
            base_keeper_round = int(
                transition_base_round
            )

            cost_type = (
                "2026 TRANSITION"
            )
        else:
            frozen_cost = reference[
                "frozen_2026_keeper_cost"
            ]

            if pd.isna(frozen_cost):
                raise ValueError(
                    f"No frozen keeper cost found for "
                    f"{keeper['player_name']}."
                )

            base_keeper_round = int(
                frozen_cost
            )

            cost_type = (
                "PRIOR COST"
            )

        output_rows.append(
            {
                "draft_slot": int(
                    keeper["draft_slot"]
                ),
                "roster_id": int(
                    keeper["roster_id"]
                ),
                "manager": keeper["manager"],
                "team_name": keeper[
                    "team_name"
                ],
                "keeper_id": keeper[
                    "keeper_id"
                ],
                "player_name": keeper[
                    "player_name"
                ],
                "position": keeper[
                    "position"
                ],
                "nfl_team": keeper[
                    "nfl_team"
                ],
                "sleeper_adp": sleeper_adp,
                "base_keeper_round": (
                    base_keeper_round
                ),
                "final_keeper_round": (
                    base_keeper_round
                ),
                "cost_type": cost_type,
                "cost_source": reference[
                    "cost_source"
                ],
                "conflict_adjustment": "",
                "reference_status": reference[
                    "reference_status"
                ],
            }
        )

    keeper_cost_df = pd.DataFrame(
        output_rows
    )

    # ------------------------------------------------------------
    # Resolve same-round conflicts.
    #
    # If a manager selects two keepers with the same base round:
    #
    # Better Sleeper ADP stays in that round.
    # Worse Sleeper ADP moves one round later.
    # ------------------------------------------------------------
    for manager, group in keeper_cost_df.groupby(
        "manager"
    ):
        if len(group) < 2:
            continue

        round_counts = (
            group[
                "base_keeper_round"
            ]
            .value_counts()
        )

        conflict_rounds = round_counts[
            round_counts > 1
        ].index.tolist()

        for conflict_round in conflict_rounds:
            conflict_indexes = group[
                group["base_keeper_round"]
                == conflict_round
            ].index.tolist()

            if len(conflict_indexes) != 2:
                raise ValueError(
                    f"{manager} has an unsupported keeper "
                    f"conflict involving more than two players "
                    f"in Round {conflict_round}."
                )

            first_index = conflict_indexes[0]
            second_index = conflict_indexes[1]

            first_adp = keeper_cost_df.loc[
                first_index,
                "sleeper_adp",
            ]

            second_adp = keeper_cost_df.loc[
                second_index,
                "sleeper_adp",
            ]

            if pd.isna(first_adp) or pd.isna(
                second_adp
            ):
                raise ValueError(
                    f"Cannot resolve same-round conflict for "
                    f"{manager} because Sleeper ADP is missing."
                )

            if first_adp < second_adp:
                better_index = first_index
                worse_index = second_index

            elif second_adp < first_adp:
                better_index = second_index
                worse_index = first_index

            else:
                raise ValueError(
                    f"Same Sleeper ADP tie prevents automatic "
                    f"keeper conflict resolution for {manager}."
                )

            better_player = (
                keeper_cost_df.loc[
                    better_index,
                    "player_name",
                ]
            )

            worse_player = (
                keeper_cost_df.loc[
                    worse_index,
                    "player_name",
                ]
            )

            keeper_cost_df.loc[
                worse_index,
                "final_keeper_round",
            ] = (
                conflict_round + 1
            )

            keeper_cost_df.loc[
                better_index,
                "conflict_adjustment",
            ] = (
                f"Same-round conflict with "
                f"{worse_player}; better Sleeper ADP "
                f"remains R{conflict_round}"
            )

            keeper_cost_df.loc[
                worse_index,
                "conflict_adjustment",
            ] = (
                f"Same-round conflict with "
                f"{better_player}; moved from "
                f"R{conflict_round} to "
                f"R{conflict_round + 1}"
            )

    keeper_cost_df[
        "final_keeper_round"
    ] = keeper_cost_df[
        "final_keeper_round"
    ].astype(int)

    # ------------------------------------------------------------
    # Calculate exact draft pick consumed by each keeper.
    # ------------------------------------------------------------
    pick_in_round_values = []
    exact_pick_values = []

    for _, keeper in keeper_cost_df.iterrows():
        round_number = int(
            keeper["final_keeper_round"]
        )

        draft_slot = int(
            keeper["draft_slot"]
        )

        round_pick = pick_in_round(
            round_number,
            draft_slot,
            team_count,
        )

        exact_pick = (
            f"{round_number}.{round_pick:02d}"
        )

        pick_in_round_values.append(
            round_pick
        )

        exact_pick_values.append(
            exact_pick
        )

    keeper_cost_df[
        "pick_in_round"
    ] = pick_in_round_values

    keeper_cost_df[
        "exact_draft_pick"
    ] = exact_pick_values

    # ------------------------------------------------------------
    # Determine whether this is still provisional or final.
    # ------------------------------------------------------------
    if datetime.now() >= KEEPER_LOCK_DEADLINE:
        selection_status = (
            "FINAL - Sleeper keeper deadline passed "
            "2026-09-01 20:00 ET"
        )
    else:
        selection_status = (
            "PROVISIONAL - Sleeper keepers may change "
            "until 2026-09-01 20:00 ET"
        )

    keeper_cost_df[
        "selection_status"
    ] = selection_status

    # ------------------------------------------------------------
    # Validation.
    # ------------------------------------------------------------
    if keeper_cost_df[
        "exact_draft_pick"
    ].duplicated().any():
        duplicates = keeper_cost_df[
            keeper_cost_df[
                "exact_draft_pick"
            ].duplicated(
                keep=False
            )
        ]

        raise ValueError(
            "Duplicate keeper draft picks detected:\n"
            + duplicates[
                [
                    "manager",
                    "player_name",
                    "exact_draft_pick",
                ]
            ].to_string(
                index=False
            )
        )

    if len(keeper_cost_df) != len(
        selected_df
    ):
        raise ValueError(
            "Selected keeper count changed during "
            "keeper-cost processing."
        )

    keeper_cost_df = (
        keeper_cost_df.sort_values(
            by=[
                "draft_slot",
                "final_keeper_round",
                "sleeper_adp",
            ]
        )
        .reset_index(
            drop=True
        )
    )

    print(
        f"Keeper selections processed: "
        f"{len(keeper_cost_df)}"
    )

    conflict_count = (
        keeper_cost_df[
            "conflict_adjustment"
        ]
        .ne("")
        .sum()
    )

    print(
        f"Conflict-related rows:       "
        f"{conflict_count}"
    )

    print(
        f"Selection status:            "
        f"{selection_status}"
    )

    print(
        "Validation:                  PASSED"
    )

    # ------------------------------------------------------------
    # Save current working keeper-cost summary.
    # ------------------------------------------------------------
    output_file = (
        processed_folder
        / "keeper_cost_summary.csv"
    )

    output_columns = [
        "draft_slot",
        "roster_id",
        "manager",
        "team_name",
        "keeper_id",
        "player_name",
        "position",
        "nfl_team",
        "sleeper_adp",
        "base_keeper_round",
        "final_keeper_round",
        "pick_in_round",
        "exact_draft_pick",
        "cost_type",
        "cost_source",
        "conflict_adjustment",
        "reference_status",
        "selection_status",
    ]

    keeper_cost_df[
        output_columns
    ].to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nSaved:")
    print(output_file)

    print("\nKeeper Cost Summary:\n")

    display_columns = [
        "draft_slot",
        "manager",
        "player_name",
        "sleeper_adp",
        "base_keeper_round",
        "final_keeper_round",
        "exact_draft_pick",
        "conflict_adjustment",
    ]

    print(
        keeper_cost_df[
            display_columns
        ].to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()