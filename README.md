# Fantasy Football Intelligence

A Python-based fantasy football data pipeline and analytics project built around the Sleeper API.

The goal is to develop a reusable fantasy football intelligence system that can collect league data, transform it into analysis-ready datasets, and eventually support draft preparation, keeper analysis, roster evaluation, trades, weekly decision support, historical analysis, and predictive modeling.

This project is also being used as a practical data analytics learning environment.

## Current Capabilities

The system currently:

- Connects to the public Sleeper API
- Identifies Sleeper leagues associated with a user account
- Downloads league information
- Downloads managers and rosters
- Downloads draft configuration and draft order
- Downloads traded draft picks
- Downloads the Sleeper NFL player database
- Converts Sleeper player IDs into player names, positions, and NFL teams
- Builds clean roster summary tables
- Builds clean keeper summary tables
- Validates roster and draft-slot relationships
- Validates keeper IDs against the player database
- Preserves original API responses as raw data
- Creates processed CSV datasets for analysis
- Uses a master update script to run the pipeline from one command
- Avoids repeatedly downloading the large NFL player database when the local copy is less than 24 hours old

## Technology

- Python 3.12
- pandas
- NumPy
- Requests
- Sleeper API
- Git
- GitHub
- Visual Studio Code

## Project Structure

```text
Fantasy-Football-Intelligence/
│
├── data/
│   ├── raw/
│   │   ├── reference/
│   │   └── <season>/<league_id>/
│   │
│   └── processed/
│       ├── reference/
│       └── <season>/<league_id>/
│
├── reports/
│
├── scripts/
│   ├── build_keeper_summary.py
│   ├── build_player_reference.py
│   ├── build_roster_summary.py
│   ├── discover_leagues.py
│   ├── pull_nfl_players.py
│   ├── pull_primary_league.py
│   ├── test_sleeper_connection.py
│   └── update_all.py
│
├── .gitignore
├── config.example.json
├── README.md
└── requirements.txt