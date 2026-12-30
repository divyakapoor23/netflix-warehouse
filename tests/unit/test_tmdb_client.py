import pytest
import logging
from tenacity import wait_none
from unittest.mock import Mock, patch
from requests import Response
from requests.exceptions import HTTPError
from requests.exceptions import Timeout

from src.ingestion.tmdb import seasons
from src.ingestion.tmdb import tv_shows
from src.ingestion.tmdb.client import TMDBClient
from src.ingestion.tmdb.client import retry_wait
from datetime import datetime, timezone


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
        
@pytest.mark.parametrize(
    "retry_after, attempt_number, expected_wait",
    [
        (None, 1, 1),
        ("15", 1, 15),
        ("2", 3, 4),
        ("invalid", 2, 2),
        ("0", 1, 1),
    ]
)
def test_retry_after_header(
    retry_after, attempt_number, expected_wait
):
    response = Response()
    response.status_code = 429

    if retry_after is not None:
        response.headers["Retry-After"] = retry_after

    exception = HTTPError(response=response)

    retry_state = Mock()
    retry_state.attempt_number = attempt_number
    retry_state.outcome.exception.return_value = exception

    assert retry_wait(retry_state) == expected_wait
    
def test_retry_after_http_date():
    response = Response()
    response.status_code = 429
    response.headers["Retry-After"] = (
        "Thu, 01 Jan 2026 12:00:30 GMT"
    )

    retry_state = Mock()
    retry_state.attempt_number = 1
    retry_state.outcome.exception.return_value = HTTPError(
        response=response
    )

    with patch("src.ingestion.tmdb.client.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(
            2026, 1, 1, 12, 0, 0,
            tzinfo=timezone.utc
        )

        assert retry_wait(retry_state) == 30
        
def test_retry_after_integration(monkeypatch):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv(
        "TMDB_BASE_URL",
        "https://api.themoviedb.org/3"
    )

    client = TMDBClient()

    failed_response = Response()
    failed_response.status_code = 429
    failed_response.headers["Retry-After"] = "15"

    success_response = Mock()
    success_response.json.return_value = {
        "id": 550,
        "title": "Fight Club"
    }

    mock_sleep = Mock()

    with patch("src.ingestion.tmdb.client.requests.get") as mock_get:
        mock_get.side_effect = [
            failed_response,
            success_response
        ]

        result = client.get.retry_with(sleep=mock_sleep)(
            client, "movie/550"
        )

        assert result["title"] == "Fight Club"
        assert mock_get.call_count == 2
        mock_sleep.assert_called_once_with(15)
        
def test_success_logging(monkeypatch, caplog):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv(
            "TMDB_BASE_URL",
            "https://api.themoviedb.org/3"
        )
        
    client = TMDBClient()
    
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"title": "Fight Club"}
    
    with patch(
        "src.ingestion.tmdb.client.requests.get",
        return_value=response
    ):
        with caplog.at_level(logging.INFO):
            client.get("movie/550")
            
    assert "TMDB request successful" in caplog.text
    assert "movie/550" in caplog.text
    assert "test-token" not in caplog.text
    
def test_pagination(monkeypatch):
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv(
        "TMDB_BASE_URL",
        "https://api.themoviedb.org/3"
    )
    
    client = TMDBClient()
    with patch.object(client,"get") as mock_get:
        mock_get.side_effect = [
            {
                "page": 1,
                "total_pages": 2,
                "results": [{"id": 101}]
            },
            {
                "page": 2,
                "total_pages": 2,
                "results": [{"id": 102}]
            }
        ]
        pages = list(client.paginate("discover/movie"))

        assert len(pages) == 2
        assert mock_get.call_count == 2
        assert pages[1]["results"][0]["id"] == 102
        
        
def test_extract_tv_shows_uses_tv_details_endpoint(monkeypatch, tmp_path):
    client = Mock()
    client.paginate.return_value = [
        {
            "page": 1,
            "results": [{"id": 337372}],
            "total_pages": 1,
        }
    ]
    client.get.return_value = {"id": 337372}
    monkeypatch.setattr(tv_shows, "TMDBClient", lambda: client)
    monkeypatch.setattr(tv_shows, "RAW_DIR", tmp_path)

    tv_shows.extract_tv_shows(limit=1)

    client.get.assert_called_once_with("tv/337372")
    
    
def test_extract_seasons_reads_saved_show_files(monkeypatch, tmp_path):
    tv_dir = tmp_path / "tv_shows"
    run_dir = tv_dir / "run-1"
    run_dir.mkdir(parents=True)
    raw_dir = tmp_path / "seasons"
    monkeypatch.setattr(seasons, "TV_DIR", tv_dir)
    monkeypatch.setattr(seasons, "RAW_DIR", raw_dir)

    for show_id in range(50):
        show = {
            "id": show_id,
            "seasons": [{"season_number": 1}],
        }
        (run_dir / f"show_{show_id}.json").write_text(
            json.dumps(show),
            encoding="utf-8",
        )

    client = Mock()
    client.get.return_value = {"name": "Season 1"}
    monkeypatch.setattr(seasons, "TMDBClient", lambda: client)

    output_dir = seasons.extract_seasons()

    assert client.get.call_count == 50
    client.get.assert_any_call("tv/0/season/1")
    assert (output_dir / "tv_0_season_1.json").exists()
