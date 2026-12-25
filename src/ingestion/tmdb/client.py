import os
import requests
from dotenv import load_dotenv


class TMDBClient:
    def __init__(self):

        # Load environment variables
        load_dotenv()
        self.access_token = os.getenv("TMDB_ACCESS_TOKEN")
        self.base_url = os.getenv("TMDB_BASE_URL")

        if not self.access_token:
            raise ValueError("TMDB access token is missing")
        if not self.base_url:
            raise ValueError("TMDB base URL is missing")

        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }

        pass

    def get(self, endpoint, params=None):
        # Construct the complete URL
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        response = requests.get(url, headers=self.headers, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
