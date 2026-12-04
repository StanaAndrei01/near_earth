import requests
import logging
from typing import Any
DEFAULT_URL: str = "https://ssd-api.jpl.nasa.gov/cad.api"
DEFAULT_PAGE_SIZE: int = 100
DEFAULT_PARAMS: dict[str, Any] = {
    "date-min": "now",
    "date-max": "+60",
    "dist-max": "0.05",       # AU; nominal close-approach distance filter
    "body": "Earth",
    "neo": "false",          # disable CAD's default NEO-only filter
    "nea-comet": "true",     # include near-Earth asteroids and comets
    "diameter": "true",      # return diameter when known; does not filter
    "fullname": "true",
    "sort": "date",
    "limit": DEFAULT_PAGE_SIZE,
    "limit-from": 1
}
DEFAULT_TIMEOUT: int = 30

def fetch_jpl_cad_data(api_url = DEFAULT_URL, params_api=DEFAULT_PARAMS, time_out=DEFAULT_TIMEOUT):
    result_final = []
    local_params = params_api.copy()
    current_page = local_params.get("limit-from", 1)
    limit = local_params.get("limit", DEFAULT_PAGE_SIZE)
    sign = None
    fields = None
    while True:
        try:
            local_params["limit-from"] = current_page
            response = requests.get(api_url, params=local_params, timeout=time_out)
            response.raise_for_status()  
            result = response.json()
            if sign is None and fields is None:
                #sign = result["signature"]
                #fields = result["fields"]
                sign = result.get("signature")
                fields = result.get("fields")
                #handles resposne without signature and fields key
        except requests.exceptions.Timeout:
            logging.error("Timeout error occurred while fetching data from JPL CAD API")
            return None
        except requests.exceptions.HTTPError as e:
            logging.error(
                "JPL HTTP error: status=%s, url=%s, response=%s",
                response.status_code,
                response.url,
                response.text[:1000]
            )
            return None
        except requests.exceptions.JSONDecodeError:
            logging.error("Error decoding JSON response from JPL CAD API")
            return None
        except requests.exceptions.RequestException as e:
            logging.error(f"An error occurred while fetching data from JPL CAD API: {e}")
            return None
        current_page += limit
        #length = len(result["data"])
        data = result.get("data", [])
        if "data" not in result and result.get("count") != 0:
            logging.error("Unexpected response: missing data")
            return None
        for row in data:
            if len(row) != len(fields):
                logging.error("Data row does not match API fields")
                return None
        length = len(data)
        if length < limit:
            result_final.extend(result.get("data", []))
            break   
        result_final.extend(result.get("data", []))
    return sign, fields, result_final
