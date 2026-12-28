import os
import requests
from dotenv import load_dotenv
from requests.exceptions import (
    Timeout,
    ConnectionError,
    HTTPError,
    JSONDecodeError
)
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception
)
import time

def is_retryable_error(exception):
        if isinstance(exception, (Timeout, ConnectionError)):
            return True
        
        if isinstance(exception, HTTPError):
            if exception.response is not None:
                return exception.response.status_code in (
                    429, 500, 502, 503, 504
                )
                
        return False
        
class TMDBClient:
    def __init__(self):

        # Load environment variables
        load_dotenv()
        self.access_token = os.getenv("TMDB_ACCESS_TOKEN")
        self.base_url = os.getenv("TMDB_BASE_URL")
        
        self.requests_per_second = 5
        self.min_request_interval = 1 / self.requests_per_second
        self.last_request_time = None

        if not self.access_token:
            raise ValueError("TMDB access token is missing")
        if not self.base_url:
            raise ValueError("TMDB base URL is missing")

        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }


    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        retry=retry_if_exception(is_retryable_error),
        reraise=True
    )
    def get(self, endpoint, params=None):
        # Construct the complete URL
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"

        try:
            self._rate_limit()
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except Timeout as e:
            raise Timeout(
                f"TMDB request timed out: {endpoint}"
            ) from e

        except ConnectionError as e:
            raise ConnectionError(
                f"Unable to connect to TMDB: {endpoint}"
            ) from e

        except HTTPError as e:
            status_code = (
                e.response.status_code
                if e.response is not None
                else "Unknown"
            )
            raise HTTPError(
                f"TMDB HTTP error {status_code}: {endpoint}",
                response=e.response,
                request=e.request
            ) from e

        except JSONDecodeError as e:
            raise ValueError(
                f"Invalid JSON response from TMDB: {endpoint}"
            ) from e

    def _rate_limit(self):
        """Enforce the minimum interval between API requests."""
        if self.last_request_time is not None:
            elapsed = time.monotonic() - self.last_request_time
            if elapsed < self.min_request_interval:
                time.sleep(self.min_request_interval - elapsed)
        self.last_request_time = time.monotonic()
        
   
    
    
    
