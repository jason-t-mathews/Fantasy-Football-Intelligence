import requests

BASE_URL = "https://api.sleeper.app/v1"

username = input("Enter your Sleeper username: ")

url = f"{BASE_URL}/user/{username}"

response = requests.get(url, timeout=30)

response.raise_for_status()

user_data = response.json()

print("\nSleeper account found:")
print(f"Username:     {user_data['username']}")
print(f"Display Name: {user_data['display_name']}")
print(f"User ID:      {user_data['user_id']}")