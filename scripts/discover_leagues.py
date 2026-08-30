import requests

BASE_URL = "https://api.sleeper.app/v1"

USER_ID = "1003036330928066560"
SPORT = "nfl"
SEASON = "2026"

url = f"{BASE_URL}/user/{USER_ID}/leagues/{SPORT}/{SEASON}"

response = requests.get(url, timeout=30)
response.raise_for_status()

leagues = response.json()

print(f"\nFound {len(leagues)} Sleeper league(s) for {SEASON}:\n")

for league in leagues:
    print(f"League Name: {league['name']}")
    print(f"League ID:   {league['league_id']}")
    print(f"Season:      {league['season']}")
    print(f"Teams:       {league['total_rosters']}")
    print(f"Status:      {league['status']}")
    print("-" * 50)