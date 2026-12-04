# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
import json

from pyspark.sql.types import StructType, StructField, StringType
from pyspark.sql.functions import current_timestamp, lit

from src.near_earth.ingestion.connectors.natural.jpl_cad import (
    fetch_jpl_cad_data
)

# --------------------------------
# 1. Configuration
# --------------------------------

TABLE_NAME = "workspace.bronze.jpl_cad_close_approaches"

# --------------------------------
# 2. Ensure Bronze schema exists
# --------------------------------

spark.sql("""
    CREATE SCHEMA IF NOT EXISTS workspace.bronze
""")

# --------------------------------
# 3. Fetch JPL CAD API data
# --------------------------------

result = fetch_jpl_cad_data()

if result is None:
    raise RuntimeError("JPL CAD ingestion failed. No data returned.")

signature, fields, rows = result

if not fields:
    raise RuntimeError("JPL CAD API returned no fields.")

if rows is None:
    raise RuntimeError("JPL CAD API returned invalid data.")

if not all(isinstance(field, str) and field for field in fields):
    raise RuntimeError("JPL CAD API returned invalid field names.")

if len(set(fields)) != len(fields):
    raise RuntimeError("JPL CAD API returned duplicate field names.")

# Prevent collisions with our metadata columns
metadata_columns = {
    "_ingested_at",
    "_source",
    "_api_signature"
}

if metadata_columns.intersection(fields):
    raise RuntimeError("API fields conflict with Bronze metadata columns.")

for row in rows:
    if row is None or len(row) != len(fields):
        raise RuntimeError("JPL CAD API returned an invalid data row.")

# --------------------------------
# 4. Create raw Spark DataFrame
# --------------------------------

raw_schema = StructType([
    StructField(field, StringType(), True)
    for field in fields
])

raw_rows = [
    [
        None if value is None else str(value)
        for value in row
    ]
    for row in rows
]

bronze_df = spark.createDataFrame(
    raw_rows,
    schema=raw_schema
)

# --------------------------------
# 5. Add ingestion metadata
# --------------------------------

signature_json = (
    json.dumps(signature, sort_keys=True)
    if signature is not None
    else None
)

bronze_df = (
    bronze_df
    .withColumn("_ingested_at", current_timestamp())
    .withColumn("_source", lit("jpl_cad_api"))
    .withColumn("_api_signature", lit(signature_json).cast("string"))
)

# --------------------------------
# 6. Write to Bronze Delta table
# --------------------------------

(
    bronze_df.write
    .format("delta")
    .mode("append")
    .saveAsTable(TABLE_NAME)
)

print(f"Successfully ingested {len(raw_rows)} records into {TABLE_NAME}")