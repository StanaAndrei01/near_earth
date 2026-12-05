
import requests
import logging
import time
from typing import Any


DEFAULT_URL: str = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"

DEFAULT_PAGE_SIZE: int = 10000

REQUEST_DELAY_SECONDS: int = 1

USER_AGENT: str = (
    "near-earth-intelligence/1.0 (contact: stanaandrei21@gmail.com)"
)

DEFAULT_FIELDS: list[str] = [
    "spkid",
    "pdes",
    "full_name",
    "kind",
    "class",
    "neo",
    "pha",
    "orbit_id",
    "epoch",
    "e",
    "a",
    "q",
    "i",
    "moid",
    "H",
    "diameter",
    "albedo"
]

DEFAULT_PARAMS: dict[str, Any] = {
    "sb-group": "neo",
    "fields": ",".join(DEFAULT_FIELDS),
    "sort": "spkid",
    "full-prec": "true",
    "limit": DEFAULT_PAGE_SIZE,
    "limit-from": 0
}

DEFAULT_TIMEOUT: int = 30


def fetch_sbdb_query_data(
    api_url=DEFAULT_URL,
    params_api=DEFAULT_PARAMS,
    time_out=DEFAULT_TIMEOUT
):
    result_final = []

    local_params = params_api.copy()

    headers = {
        "User-Agent": USER_AGENT
    }

    try:
        current_page = int(local_params.get("limit-from", 0))
        limit = int(local_params.get("limit", DEFAULT_PAGE_SIZE))

        if current_page < 0 or limit <= 0:
            logging.error("Invalid pagination parameters")
            return None

    except (TypeError, ValueError):
        logging.error("Invalid pagination parameter types")
        return None

    sign = None
    fields = None

    while True:
        try:
            local_params["limit-from"] = current_page

            response = requests.get(
                api_url,
                params=local_params,
                headers=headers,
                timeout=time_out
            )

            response.raise_for_status()

            result = response.json()

            if not isinstance(result, dict):
                logging.error("Unexpected response format from JPL SBDB API")
                return None

            if "error" in result:
                logging.error(
                    "JPL SBDB API error: %s",
                    result.get("error")
                )
                return None

            if sign is None and fields is None:
                sign = result.get("signature")
                fields = result.get("fields")

                if not isinstance(fields, list):
                    logging.error(
                        "Unexpected response: missing or invalid fields"
                    )
                    return None

        except requests.exceptions.Timeout:
            logging.error(
                "Timeout error occurred while fetching data from JPL SBDB API"
            )
            return None

        except requests.exceptions.HTTPError:
            logging.error(
                "JPL SBDB HTTP error: status=%s, url=%s, response=%s",
                response.status_code,
                response.url,
                response.text[:1000]
            )
            return None

        except requests.exceptions.JSONDecodeError:
            logging.error(
                "Error decoding JSON response from JPL SBDB API"
            )
            return None

        except requests.exceptions.RequestException as e:
            logging.error(
                "An error occurred while fetching data from JPL SBDB API: %s",
                e
            )
            return None

        if "data" not in result:
            logging.error("Unexpected response: missing data")
            return None

        data = result.get("data")

        if not isinstance(data, list):
            logging.error("Unexpected response: data is not a list")
            return None

        for row in data:
            if not isinstance(row, list) or len(row) != len(fields):
                logging.error("Data row does not match API fields")
                return None

        length = len(data)

        result_final.extend(data)

        if length < limit:
            break

        current_page += limit

        # Give JPL's API time between consecutive requests
        time.sleep(REQUEST_DELAY_SECONDS)

    return sign, fields, result_final

