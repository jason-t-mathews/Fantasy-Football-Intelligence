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

    name = str(name).strip().lower()

    # Standardize apostrophes.
    name = name.replace("’", "'")

    # Remove punctuation.
    name = re.sub(r"[.\-']", "", name)

    # Remove common suffixes.
    name = re.sub(
        r"\s+(jr|sr|ii|iii|iv|v)$",
        "",
        name,
        flags=re.IGNORECASE,
    )

    # Collapse repeated spaces.
    name = re.sub(r"\s+", " ", name).strip()

    return name


def parse_player_field(player_field):
    """
    Split FantasyPros 'Player (Bye)' into:
    player name, NFL team, and bye week.

    Example:
    James Cook III   BUF (7)
    """
    if pd.isna(player_field):
        return "", "", None

    value = str(player_field).strip()

    match = re.match(
        r"^(.*?)\s{2,}([A-Z]{2,3})\s+\((\d+)\)$",
        value,
    )

    if match:
        player_name = match.group(1).strip()
        nfl_team = match.group(2).strip()
        bye_week = int(match.group(3))

        return player_name, nfl_team, bye_week

    # Some free agents or unusual FantasyPros entries
    # may not contain a team/bye designation.
    return value, "", None


def parse_position(pos_value):
    """
    Convert FantasyPros position rank into position and rank.

    Example:
    RB12 -> RB, 12
    WR3  -> WR, 3
    """
    if pd.isna(pos_value):
        return "", None

    value = str(pos_value).strip()

    match = re.match(r"^([A-Za-z]+)(\d+)?$", value)

    if not match:
        return value, None

    position = match.group(1).upper()
    position_rank = match.group(2)

    if position_rank is not None:
        position_rank = int(position_rank)

    return position, position_rank


def main():
    config = load_json(CONFIG_FILE)

    season = config["current_season"]
    league_id = config["primary_league"]["league_id"]
    league_name = config["primary_league"]["name"]

    processed_folder = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / season
        / league_id
    )

    keeper_file = processed_folder / "keeper_cost_summary.csv"

    if not ADP_FILE.exists():
        raise FileNotFoundError(
            f"ADP file not found:\n{ADP_FILE}"
        )

    if not keeper_file.exists():
        raise FileNotFoundError(
            f"Keeper cost file not found:\n{keeper_file}"
        )

    print(f"\n{league_name} - {season}")
    print("=" * 80)
    print("Building available player pool...")
    print(f"ADP source: {ADP_FILE.name}")

    # ------------------------------------------------------------
    # Load the final Aug. 30 FantasyPros ADP export.
    # ------------------------------------------------------------
    adp_df = pd.read_csv(ADP_FILE)

    required_adp_columns = {
        "Rank",
        "Player (Bye)",
        "POS",
        "Sleeper",
    }

    missing_columns = required_adp_columns - set(adp_df.columns)

    if missing_columns:
        raise ValueError(
            "FantasyPros file is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    print(f"FantasyPros rows loaded: {len(adp_df)}")

    # ------------------------------------------------------------
    # Parse FantasyPros player information.
    # ------------------------------------------------------------
    parsed_players = adp_df["Player (Bye)"].apply(
        parse_player_field
    )

    adp_df["player_name"] = parsed_players.apply(
        lambda value: value[0]
    )

    adp_df["nfl_team"] = parsed_players.apply(
        lambda value: value[1]
    )

    adp_df["bye_week"] = parsed_players.apply(
        lambda value: value[2]
    )

    parsed_positions = adp_df["POS"].apply(
        parse_position
    )

    adp_df["position"] = parsed_positions.apply(
        lambda value: value[0]
    )

    adp_df["position_rank"] = parsed_positions.apply(
        lambda value: value[1]
    )

    adp_df["normalized_name"] = adp_df[
        "player_name"
    ].apply(normalize_name)

    # Convert ranking columns to numeric when possible.
    numeric_columns = [
        "Rank",
        "ESPN",
        "Sleeper",
        "CBS",
        "RTSports",
        "Fantrax",
        "AVG",
        "Real-Time",
    ]

    for column in numeric_columns:
        if column in adp_df.columns:
            adp_df[column] = pd.to_numeric(
                adp_df[column],
                errors="coerce",
            )

    # ------------------------------------------------------------
    # Load currently selected Sleeper keepers.
    # ------------------------------------------------------------
    keeper_df = pd.read_csv(
        keeper_file,
        dtype={"keeper_id": str},
    )

    keeper_df["normalized_name"] = keeper_df[
        "player_name"
    ].apply(normalize_name)

    print(f"Current Sleeper keepers: {len(keeper_df)}")

    # ------------------------------------------------------------
    # Match every keeper against the FantasyPros ADP file.
    # ------------------------------------------------------------
    keeper_audit_rows = []
    matched_adp_indexes = set()

    for _, keeper in keeper_df.iterrows():
        normalized_keeper = keeper["normalized_name"]

        matches = adp_df[
            adp_df["normalized_name"] == normalized_keeper
        ]

        if len(matches) == 0:
            raise ValueError(
                f"Keeper not found in FantasyPros ADP: "
                f"{keeper['player_name']}"
            )

        if len(matches) > 1:
            raise ValueError(
                f"Multiple FantasyPros matches found for keeper: "
                f"{keeper['player_name']}"
            )

        match_index = matches.index[0]
        matched_player = matches.iloc[0]

        matched_adp_indexes.add(match_index)

        keeper_audit_rows.append(
            {
                "manager": keeper["manager"],
                "team_name": keeper["team_name"],
                "keeper_id": keeper["keeper_id"],
                "keeper_name": keeper["player_name"],
                "fantasypros_name": matched_player[
                    "player_name"
                ],
                "position": matched_player["position"],
                "nfl_team": matched_player["nfl_team"],
                "fantasypros_rank": matched_player["Rank"],
                "sleeper_adp": matched_player["Sleeper"],
                "final_keeper_round": keeper[
                    "final_keeper_round"
                ],
                "match_status": "MATCHED AND REMOVED",
            }
        )

    keeper_audit_df = pd.DataFrame(
        keeper_audit_rows
    )

    # ------------------------------------------------------------
    # Remove selected keepers from the draftable player pool.
    # ------------------------------------------------------------
    available_df = adp_df.drop(
        index=list(matched_adp_indexes)
    ).copy()

    # Sort by Sleeper ADP because Sleeper is the league's
    # final keeper-cost ADP source.
    available_df = available_df.sort_values(
        by=["Sleeper", "Rank"],
        na_position="last",
    ).reset_index(drop=True)

    # Add an easy-to-reference pool order.
    available_df.insert(
        0,
        "pool_order_by_sleeper_adp",
        range(1, len(available_df) + 1),
    )

    # Put human-readable fields first while preserving
    # the original FantasyPros source columns.
    preferred_columns = [
        "pool_order_by_sleeper_adp",
        "player_name",
        "position",
        "position_rank",
        "nfl_team",
        "bye_week",
        "Sleeper",
        "Rank",
        "AVG",
        "ESPN",
        "CBS",
        "RTSports",
        "Fantrax",
        "Real-Time",
        "Player (Bye)",
        "POS",
        "normalized_name",
    ]

    available_columns = [
        column
        for column in preferred_columns
        if column in available_df.columns
    ]

    available_df = available_df[
        available_columns
    ]

    # ------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------
    expected_available = len(adp_df) - len(keeper_df)

    if len(matched_adp_indexes) != len(keeper_df):
        raise ValueError(
            "Not every keeper produced one unique ADP match."
        )

    if len(available_df) != expected_available:
        raise ValueError(
            f"Expected {expected_available} available players, "
            f"but generated {len(available_df)}."
        )

    remaining_keeper_names = set(
        available_df["normalized_name"]
    ) & set(
        keeper_df["normalized_name"]
    )

    if remaining_keeper_names:
        raise ValueError(
            "One or more selected keepers remain in the "
            "available player pool."
        )

    print(f"Keeper matches found:     {len(matched_adp_indexes)}")
    print(f"Players removed:          {len(matched_adp_indexes)}")
    print(f"Available players:        {len(available_df)}")
    print("Validation:               PASSED")

    # ------------------------------------------------------------
    # Save outputs.
    # ------------------------------------------------------------
    available_output = (
        processed_folder
        / "available_player_pool.csv"
    )

    audit_output = (
        processed_folder
        / "keeper_adp_match_audit.csv"
    )

    available_df.to_csv(
        available_output,
        index=False,
        encoding="utf-8-sig",
    )

    keeper_audit_df.to_csv(
        audit_output,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nSaved:")
    print(available_output)
    print(audit_output)

    # ------------------------------------------------------------
    # Display the top 30 currently available players.
    # ------------------------------------------------------------
    print("\nTop 30 Available Players by Sleeper ADP:\n")

    display_columns = [
        "pool_order_by_sleeper_adp",
        "player_name",
        "position",
        "nfl_team",
        "Sleeper",
        "Rank",
    ]

    print(
        available_df[
            display_columns
        ].head(30).to_string(index=False)
    )

    if datetime.now() >= datetime(2026, 9, 1, 20, 0, 0):
        status = "FINAL - Sleeper keeper deadline has passed."
    else:
        status = (
            "PROVISIONAL - Sleeper keepers may change until "
            "2026-09-01 20:00 ET."
        )

    print(f"\nSTATUS: {status}")


if __name__ == "__main__":
    main()