import os

import dagster as dg
from dagster_aws.s3 import S3Resource
from dagster_iceberg.config import IcebergCatalogConfig
from dagster_iceberg.io_manager.arrow import PyArrowIcebergIOManager

NAMESPACE = os.environ["MASTR_ICEBERG_NAMESPACE"]


def _catalog_properties() -> dict[str, str]:
    return {
        "type": "rest",
        "uri": os.environ["MASTR_ICEBERG_REST_URI"],
        "warehouse": os.environ["MASTR_ICEBERG_WAREHOUSE"],
        "s3.endpoint": os.environ["MASTR_S3_ENDPOINT"],
        "s3.access-key-id": os.environ["MASTR_S3_ACCESS_KEY_ID"],
        "s3.secret-access-key": os.environ["MASTR_S3_SECRET_ACCESS_KEY"],
    }


@dg.definitions
def resources() -> dg.Definitions:
    catalog_properties = _catalog_properties()
    raw_endpoint = os.environ["MASTR_RAW_S3_ENDPOINT"]
    return dg.Definitions(
        resources={
            "io_manager": PyArrowIcebergIOManager(
                name="rest_catalog",
                config=IcebergCatalogConfig(properties=catalog_properties),
                namespace=NAMESPACE,
            ),
            # Read-only raw-archive source (rustfs "raw-r" credentials,
            # deliberately separate from the write-path MASTR_S3_* creds
            # above).
            "mastr_raw_s3": S3Resource(
                endpoint_url=raw_endpoint,
                aws_access_key_id=os.environ["MASTR_RAW_S3_ACCESS_KEY_ID"],
                aws_secret_access_key=os.environ[
                    "MASTR_RAW_S3_SECRET_ACCESS_KEY"
                ],
                use_ssl=raw_endpoint.startswith("https://"),
            ),
        }
    )
