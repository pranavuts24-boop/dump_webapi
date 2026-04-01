
token='019d433c-1506-718d-a18e-453f01c0a868|L0V7Lf7U4HKpCf22AFTTNbL287QRRrUZQbxt5dBH1590445a'




import requests
import json
# Define the API token and endpoint URL



API_TOKEN = token
BASE_URL = 'https://fr24api.flightradar24.com/api'
ENDPOINT = '/usage'
# Define the headers, including the Authorization header with your API token
headers = {
    'Accept': 'application/json',
    'Authorization': f'Bearer {API_TOKEN}',
    'Accept-Version': 'v1'
}
# Construct the full URL
url = f"{BASE_URL}{ENDPOINT}"
# Make the GET request to the API
response = requests.get(url, headers=headers)
# Check if the request was successful
if response.status_code == 200:
    # Parse and print the JSON response
    usage_data = response.json()
    print("Usage Data:")
    print(json.dumps(usage_data, indent=2))
else:
    print(f"Error: {response.status_code}")
    print(response.text)