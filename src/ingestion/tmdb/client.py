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
import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

logger = logging.getLogger(__name__)

def is_retryable_error(exception):
    if isinstance(exception, (Timeout, ConnectionError)):
        return True

    if isinstance(exception, HTTPError):
        if exception.response is not None:
            return exception.response.status_code in (
                429, 500, 502, 503, 504
            )

    return False


def retry_wait(retry_state):
    backoff = wait_exponential(
        multiplier=1,
        min=1,
        max=30
    )(retry_state)

    exception = retry_state.outcome.exception()

    if isinstance(exception, HTTPError):
        response = exception.response

        if response is not None:
            retry_after = response.headers.get("Retry-After")

            if retry_after:
                try:
                    if retry_after.isdigit():
                        delay = int(retry_after)
                    else:
                        retry_date = parsedate_to_datetime(
                            retry_after
                        )

                        delay = (
                            retry_date
                            - datetime.now(timezone.utc)
                        ).total_seconds()

                    return max(backoff, delay)

                except (ValueError, TypeError, OverflowError):
                    pass

    return backoff      

def retry_log(retry_state):
    exception = retry_state.outcome.exception()
    
    logger.warning(
        "TMDB retry scheduled | attempt=%s | "
        "next_attempt=%s | wait=%.2fs | error=%s",
        retry_state.attempt_number,
        retry_state.attempt_number + 1,
        retry_state.next_action.sleep,
        type(exception).__name__
    )
     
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
        wait=retry_wait,
        retry=retry_if_exception(is_retryable_error),
        before_sleep=retry_log,
        reraise=True
)
    def get(self, endpoint, params=None):
        # Construct the complete URL
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"

        try:
            self._rate_limit()
            
            start_time = time.monotonic()
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            elapsed_time = time.monotonic() - start_time
            logger.info(
                "TMDB request successful | endpoint=%s |"
                "status=%s | latency=%0.3fs",
                endpoint.split("?")[0],
                response.status_code,
                elapsed_time
            )
            return data
        
        except Timeout as e:
            logger.warning(
                "TMDB request timed out | endpoint=%s",
                endpoint.split("?")[0],
            )
            raise Timeout(
                f"TMDB request timed out: {endpoint}"
            ) from e
        except ConnectionError as e:
            logger.warning(
                "TMDB connection failed | endpoint=%s",
                endpoint.split("?")[0]
            )
            raise ConnectionError(
                f"Unable to connect to TMDB: {endpoint}"
            ) from e

        except HTTPError as e:
            status_code = (
                e.response.status_code
                if e.response is not None
                else "Unknown"
            )
            logger.log(
                logging.WARNING if is_retryable_error(e)
                else logging.ERROR,
                "TMDB HTTP failure | endpoint=%s | status=%s",
                endpoint.split("?")[0],
                status_code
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
            raise ValueError(
                f"Invalid JSON response from TMDB: {endpoint}"
            ) from e
    def _rate_limit(self):
        """Enforce the minimum interval between API requests."""
        if self.last_request_time is not None:
            elapsed = time.monotonic() - self.last_request_time
            if elapsed < self.min_request_interval:
                delay = self.min_request_interval - elapsed

                logger.debug("TMDB rate limit | wait=%.3fs",
                             delay
                )
                time.sleep(delay)
        self.last_request_time = time.monotonic()
    
    def paginate(self, endpoint, params=None, max_pages=500):
        "Iterate over paginated TMDB API responses"
        
        if not 1 <= max_pages <=500:
            raise ValueError("max_pages must be between 1 and 500")
        query_params = dict(params or {})
        
        for page in range(1, max_pages + 1):
            query_params["page"] = page
            
            data = self.get(endpoint, params=query_params)
            
            logger.info(
                "TMDB page retrieved | endpoint=%s | page=%s",
                endpoint.split("?")[0],
                page
            )
            yield data
            if page >= data["total_pages"]:
                break
   

        
    
