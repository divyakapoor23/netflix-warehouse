import pytest
from tenacity import wait_none
from unittest.mock import Mock, patch
from requests import Response
from requests.exceptions import HTTPError
from requests.exceptions import Timeout

from src.ingestion.tmdb.client import TMDBClient


def test_retry_after_timeout(monkeypatch):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")
    client = TMDBClient()

    mock_response = Mock()
    mock_response.json.return_value = {
        "id": 550,
        "title": "Fight Club",
    }

    with patch("src.ingestion.tmdb.client.requests.get") as mock_get:
        mock_get.side_effect = [
            Timeout("Simulated timeout"),
            mock_response,
        ]

        result = client.get("movie/550")

        assert result["title"] == "Fight Club"
        assert mock_get.call_count == 2
        
def test_retry_exhaustion(monkeypatch):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")
    client = TMDBClient()
    
    with patch("src.ingestion.tmdb.client.requests.get") as mock_get:
        mock_get.side_effect = Timeout("Persistent timeout")
        
        with pytest.raises(Timeout):
            client.get.retry_with(wait=wait_none())(
                client, "movie/550"
            )
            
        assert mock_get.call_count == 5
        
@pytest.mark.parametrize(
    "status_code, expected_attempts",
    [
        (400, 1),
        (401, 1),
        (403, 1),
        (404, 1),
        (429, 5),
        (500, 5),
        (502, 5),
        (503, 5),
        (504, 5),
    ]
)

def test_http_error_retry(
    monkeypatch, status_code, expected_attempts
):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test_token")
    monkeypatch.setenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")
    
    client = TMDBClient()
    response = Response()
    response.status_code = status_code
    response.url = "https://api.themoviedb.org/3/movie/550"
    
    with patch("src.ingestion.tmdb.client.requests.get") as mock_get:
        mock_get.return_value = response
        with pytest.raises(HTTPError) as error:
            client.get.retry_with(wait = wait_none())(
                client, "movie/550"
            )
        assert mock_get.call_count == expected_attempts
        assert error.value.response.status_code == status_code
        
        
def test_invalid_json(monkeypatch):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")
    
    client = TMDBClient()
    response = Response()
    response.status_code = 200
    response.url = "https://api.themoviedb.org/3/movie/550"
    response_content = b"Invalid JSON response"
    with patch("src.ingestion.tmdb.client.requests.get") as mock_get:
        mock_get.return_value = response
        
        with pytest.raises(ValueError, match="Invalid JSON"):
            client.get("movie/550")
        
        assert mock_get.call_count == 1
        
def test_rate_limiting(monkeypatch):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv(
        "TMDB_BASE_URL",
        "https://api.themoviedb.org/3"
    )

    client = TMDBClient()

    with patch("src.ingestion.tmdb.client.time") as mock_time:
        mock_time.monotonic.side_effect = [
            100.0,
            100.05,
            100.2
        ]

        client._rate_limit()
        mock_time.sleep.assert_not_called()

        client._rate_limit()
        mock_time.sleep.assert_called_once()

        assert mock_time.sleep.call_args.args[0] == pytest.approx(0.15)