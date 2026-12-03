
import requests
from unittest.mock import Mock, patch

from near_earth.ingestion.connectors.natural.jpl_cad import (
    fetch_jpl_cad_data,
    DEFAULT_PARAMS,
    DEFAULT_TIMEOUT,
    DEFAULT_PAGE_SIZE
)


API_PATH = "near_earth.ingestion.connectors.natural.jpl_cad.requests.get"

FIELDS = ["des", "orbit_id", "jd"]

SIGNATURE = {
    "source": "NASA/JPL SBDB Close Approach Data API",
    "version": "1.5"
}


def mock_response(data, count=None):
    response = Mock()

    result = {
        "signature": SIGNATURE,
        "fields": FIELDS,
        "data": data
    }

    if count is not None:
        result["count"] = count

    response.json.return_value = result
    response.raise_for_status.return_value = None

    return response


def empty_response():
    response = Mock()

    response.json.return_value = {
        "signature": SIGNATURE,
        "count": 0
    }

    response.raise_for_status.return_value = None

    return response


# 1. Single batch
def test_single_batch():

    data = [
        ["443", "174", "2461948"],
        ["99942", "206", "2461949"]
    ]

    with patch(API_PATH, return_value=mock_response(data)) as mock_get:

        result = fetch_jpl_cad_data(
            params_api={"limit": 3, "limit-from": 1}
        )

    assert result[0] == SIGNATURE
    assert result[1] == FIELDS
    assert result[2] == data
    assert mock_get.call_count == 1


# 2. Multiple batches and pagination
def test_multiple_batches():

    batch_1 = [
        ["443", "174", "2461948"],
        ["99942", "206", "2461949"]
    ]

    batch_2 = [
        ["2024 AB", "42", "2461950"]
    ]

    responses = [
        mock_response(batch_1),
        mock_response(batch_2)
    ]

    requested_params = []

    def fake_get(url, params, timeout):
        requested_params.append(params.copy())
        return responses.pop(0)

    with patch(API_PATH, side_effect=fake_get):

        result = fetch_jpl_cad_data(
            params_api={"limit": 2, "limit-from": 1}
        )

    assert result[2] == batch_1 + batch_2
    assert [p["limit-from"] for p in requested_params] == [1, 3]


# 3. Exact page multiple (empty final response)
def test_exact_page_multiple():

    batch = [
        ["443", "174", "2461948"],
        ["99942", "206", "2461949"]
    ]

    responses = [
        mock_response(batch),
        empty_response()
    ]

    with patch(API_PATH, side_effect=responses) as mock_get:

        result = fetch_jpl_cad_data(
            params_api={"limit": 2, "limit-from": 1}
        )

    assert result[2] == batch
    assert mock_get.call_count == 2


# 4. Initially empty API response
def test_empty_response():

    with patch(API_PATH, return_value=empty_response()):

        result = fetch_jpl_cad_data()

    assert result == (SIGNATURE, None, [])


# 5. Default parameters are not modified
def test_default_params_not_modified():

    original_params = DEFAULT_PARAMS.copy()

    with patch(
        API_PATH,
        return_value=mock_response([["443", "174", "2461948"]])
    ):

        fetch_jpl_cad_data()

    assert DEFAULT_PARAMS == original_params


# 6. Default timeout and page size
def test_default_settings():

    with patch(
        API_PATH,
        return_value=mock_response([["443", "174", "2461948"]])
    ) as mock_get:

        fetch_jpl_cad_data()

    call_kwargs = mock_get.call_args.kwargs

    assert call_kwargs["timeout"] == DEFAULT_TIMEOUT
    assert call_kwargs["params"]["limit"] == DEFAULT_PAGE_SIZE
    assert call_kwargs["params"]["limit-from"] == 1


# 7. Timeout handling
def test_timeout():

    with patch(
        API_PATH,
        side_effect=requests.exceptions.Timeout
    ):

        result = fetch_jpl_cad_data()

    assert result is None


# 8. HTTP error handling
def test_http_error():

    response = Mock()
    response.raise_for_status.side_effect = requests.exceptions.HTTPError

    with patch(API_PATH, return_value=response):

        result = fetch_jpl_cad_data()

    assert result is None


# 9. Invalid JSON handling
def test_invalid_json():

    response = Mock()
    response.raise_for_status.return_value = None

    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "", 0
    )

    with patch(API_PATH, return_value=response):

        result = fetch_jpl_cad_data()

    assert result is None


# 10. Connection error handling
def test_connection_error():

    with patch(
        API_PATH,
        side_effect=requests.exceptions.ConnectionError
    ):

        result = fetch_jpl_cad_data()

    assert result is None


# 11. Missing data with non-zero count
def test_missing_data():

    response = Mock()

    response.json.return_value = {
        "signature": SIGNATURE,
        "count": 10
    }

    response.raise_for_status.return_value = None

    with patch(API_PATH, return_value=response):

        result = fetch_jpl_cad_data()

    assert result is None


# 12. Invalid row length
def test_invalid_row():

    data = [
        ["443", "174"]  # Expected 3 fields
    ]

    with patch(API_PATH, return_value=mock_response(data)):

        result = fetch_jpl_cad_data(
            params_api={"limit": 10, "limit-from": 1}
        )

    assert result is None
