near_earth/
│
├── .git/
├── pyproject.toml
├── README.md
│
├── src/
│   └── near_earth/
│       ├── __init__.py
│       └── ingestion/
│           ├── __init__.py
│           └── connectors/
│               ├── __init__.py
│               └── natural/
│                   ├── __init__.py
│                   ├── jpl_cad.py
│                   ├── jpl_sbdb.py
│                   ├── jpl_horizons.py
│                   └── jpl_sentry.py
│
├── notebooks/
│   ├── ingestion/
│   │   ├── 01_cad_ingestion
│   │   ├── 02_sbdb_ingestion
│   │   ├── 03_horizons_ingestion
│   │   └── 04_sentry_ingestion
│   ├── transformations/
│   └── quality/
│
└── tests/

CAD = "https://ssd-api.jpl.nasa.gov/cad.api"

SBDB = "https://ssd-api.jpl.nasa.gov/sbdb.api"

HORIZONS = "https://ssd.jpl.nasa.gov/api/horizons.api"

SENTRY = "https://ssd-api.jpl.nasa.gov/sentry.api"

SBDB Query API

https://ssd-api.jpl.nasa.gov/sbdb_query.api

run the local tests using:
 PYTHONPATH=src python -m pytest -v tests/natural/test_jpl_cad.py
 or    python -m pytest -v      ,(dont dlete pytest.ini) in root dir
 