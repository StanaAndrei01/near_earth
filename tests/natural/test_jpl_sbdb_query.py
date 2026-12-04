import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = PROJECT_ROOT / "src"

sys.path.insert(0, str(SRC_DIR))

import near_earth.ingestion.connectors.natural.jpl_sbdb_query as jpl_sbdb

FIELDS = ["spkid", "pdes"]

SIGNATURE = {
    "version": "1.0",
    "source": "NASA/JPL SBDB"
}

ROWS = [
    ["2000433", "433"],
    ["2000719", "719"],
]


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def make_payload(data, fields=FIELDS):
    """Build a simulated successful SBDB response."""

    return {
        "signature": SIGNATURE,
        "count": str(len(data)),
        "fields": fields,
        "data": data
    }


def make_response(payload=None):
    """Create a mocked HTTP response."""

    response = Mock()

    response.status_code = 200
    response.url = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"
    response.text = ""

    response.json.return_value = payload
    response.raise_for_status.return_value = None

    return response


def patch_get(monkeypatch, responses):
    """
    Replace requests.get with a mock.

    Also save copies of request parameters because the
    connector modifies its local_params dictionary
    during pagination.
    """

    requested_params = []
    remaining_responses = list(responses)

    def fake_get(*args, **kwargs):

        requested_params.append({
            "url": args[0],
            "params": kwargs["params"].copy(),
            "timeout": kwargs["timeout"]
        })

        if not remaining_responses:
            raise AssertionError("Unexpected additional API request")

        result = remaining_responses.pop(0)

        if isinstance(result, BaseException):
            raise result

        return result

    mock_get = Mock(side_effect=fake_get)

    monkeypatch.setattr(
        jpl_sbdb.requests,
        "get",
        mock_get
    )

    return mock_get, requested_params


# --------------------------------------------------
# 1. SUCCESSFUL REQUESTS
# --------------------------------------------------

def test_single_page_success(monkeypatch):

    response = make_response(make_payload(ROWS))

    mock_get, requested_params = patch_get(
        monkeypatch,
        [response]
    )

    result = jpl_sbdb.fetch_sbdb_query_data()

    assert result == (SIGNATURE, FIELDS, ROWS)

    mock_get.assert_called_once()

    request = requested_params[0]

    assert request["url"] == jpl_sbdb.DEFAULT_URL
    assert request["timeout"] == jpl_sbdb.DEFAULT_TIMEOUT

    assert request["params"]["sb-group"] == "neo"
    assert request["params"]["limit"] == 100
    assert request["params"]["limit-from"] == 0

    assert request["params"]["fields"] == ",".join(
        jpl_sbdb.DEFAULT_FIELDS
    )


def test_empty_response(monkeypatch):

    response = make_response(make_payload([]))

    patch_get(monkeypatch, [response])

    result = jpl_sbdb.fetch_sbdb_query_data()

    assert result == (SIGNATURE, FIELDS, [])


def test_partial_page(monkeypatch):

    params = {
        "sb-group": "neo",
        "fields": "spkid,pdes",
        "limit": 5,
        "limit-from": 0
    }

    rows = [["2000433", "433"]]

    response = make_response(make_payload(rows))

    mock_get, requested_params = patch_get(
        monkeypatch,
        [response]
    )

    result = jpl_sbdb.fetch_sbdb_query_data(
        params_api=params
    )

    assert result == (SIGNATURE, FIELDS, rows)

    assert mock_get.call_count == 1
    assert requested_params[0]["params"]["limit-from"] == 0


# --------------------------------------------------
# 2. PAGINATION
# --------------------------------------------------

def test_multiple_pages(monkeypatch):

    params = {
        "sb-group": "neo",
        "fields": "spkid,pdes",
        "limit": 2,
        "limit-from": 0
    }

    first_page = make_response(
        make_payload(ROWS)
    )

    second_rows = [
        ["2000320", "320"]
    ]

    second_page = make_response(
        make_payload(second_rows)
    )

    mock_get, requested_params = patch_get(
        monkeypatch,
        [first_page, second_page]
    )

    result = jpl_sbdb.fetch_sbdb_query_data(
        params_api=params
    )

    expected_rows = ROWS + second_rows

    assert result == (
        SIGNATURE,
        FIELDS,
        expected_rows
    )

    assert mock_get.call_count == 2

    offsets = [
        request["params"]["limit-from"]
        for request in requested_params
    ]

    assert offsets == [0, 2]


def test_exact_page_multiple(monkeypatch):

    """
    If the final page contains exactly `limit` records,
    the connector needs another request to discover
    that there are no more records.
    """

    params = {
        "sb-group": "neo",
        "fields": "spkid,pdes",
        "limit": 2,
        "limit-from": 0
    }

    first_page = make_response(
        make_payload(ROWS)
    )

    second_page = make_response(
        make_payload(ROWS)
    )

    third_page = make_response(
        make_payload([])
    )

    mock_get, requested_params = patch_get(
        monkeypatch,
        [first_page, second_page, third_page]
    )

    result = jpl_sbdb.fetch_sbdb_query_data(
        params_api=params
    )

    assert result == (
        SIGNATURE,
        FIELDS,
        ROWS + ROWS
    )

    assert mock_get.call_count == 3

    offsets = [
        request["params"]["limit-from"]
        for request in requested_params
    ]

    assert offsets == [0, 2, 4]


def test_custom_start_position(monkeypatch):

    params = {
        "sb-group": "neo",
        "fields": "spkid,pdes",
        "limit": 2,
        "limit-from": 10
    }

    original_params = params.copy()

    response = make_response(
        make_payload([ROWS[0]])
    )

    mock_get, requested_params = patch_get(
        monkeypatch,
        [response]
    )

    result = jpl_sbdb.fetch_sbdb_query_data(
        params_api=params
    )

    assert result == (SIGNATURE, FIELDS, [ROWS[0]])

    assert requested_params[0]["params"]["limit-from"] == 10

    # Original dictionary must remain unchanged
    assert params == original_params

    assert mock_get.call_count == 1


# --------------------------------------------------
# 3. HTTP AND CONNECTION ERRORS
# --------------------------------------------------

@pytest.mark.parametrize(
    "error, expected_log",
    [
        (
            requests.exceptions.Timeout("Timeout"),
            "Timeout error"
        ),
        (
            requests.exceptions.ConnectionError("Connection failed"),
            "An error occurred"
        )
    ]
)
def test_request_errors(monkeypatch, caplog, error, expected_log):

    patch_get(monkeypatch, [error])

    result = jpl_sbdb.fetch_sbdb_query_data()

    assert result is None

    assert expected_log in caplog.text


def test_http_error(monkeypatch, caplog):

    response = make_response()

    response.status_code = 500
    response.text = "Internal Server Error"

    response.raise_for_status.side_effect = (
        requests.exceptions.HTTPError("500 Server Error")
    )

    patch_get(monkeypatch, [response])

    result = jpl_sbdb.fetch_sbdb_query_data()

    assert result is None

    assert "JPL SBDB HTTP error" in caplog.text


# --------------------------------------------------
# 4. JSON ERRORS
# --------------------------------------------------

def test_json_decode_error(monkeypatch, caplog):

    response = make_response()

    response.json.side_effect = (
        requests.exceptions.JSONDecodeError(
            "Invalid JSON",
            "not valid json",
            0
        )
    )

    patch_get(monkeypatch, [response])

    result = jpl_sbdb.fetch_sbdb_query_data()

    assert result is None

    assert "Error decoding JSON" in caplog.text


# --------------------------------------------------
# 5. INVALID API RESPONSES
# --------------------------------------------------

@pytest.mark.parametrize(
    "payload",
    [
        # API returned something other than a dictionary
        ["unexpected", "response"],

        # Missing fields
        {
            "signature": SIGNATURE,
            "data": []
        },

        # Fields have an unexpected type
        {
            "signature": SIGNATURE,
            "fields": "spkid,pdes",
            "data": []
        },

        # Missing data
        {
            "signature": SIGNATURE,
            "fields": FIELDS
        },

        # Row length does not match fields
        {
            "signature": SIGNATURE,
            "fields": FIELDS,
            "data": [["2000433"]]
        },

        # Rows should be lists, not dictionaries
        {
            "signature": SIGNATURE,
            "fields": FIELDS,
            "data": [
                {"spkid": "2000433", "pdes": "433"}
            ]
        },

        # Data must be a list
        {
            "signature": SIGNATURE,
            "fields": FIELDS,
            "data": None
        }
    ]
)
def test_invalid_api_responses(monkeypatch, payload):

    response = make_response(payload)

    patch_get(monkeypatch, [response])

    result = jpl_sbdb.fetch_sbdb_query_data()

    assert result is None


# --------------------------------------------------
# 6. INVALID ROW ON A LATER PAGE
# --------------------------------------------------

def test_invalid_row_on_second_page(monkeypatch):

    params = {
        "sb-group": "neo",
        "fields": "spkid,pdes",
        "limit": 2,
        "limit-from": 0
    }

    first_page = make_response(
        make_payload(ROWS)
    )

    second_page = make_response(
        make_payload([["2000433"]])
    )

    patch_get(
        monkeypatch,
        [first_page, second_page]
    )

    result = jpl_sbdb.fetch_sbdb_query_data(
        params_api=params
    )

    assert result is None
