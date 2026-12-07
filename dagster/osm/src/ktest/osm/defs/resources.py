import os

import dagster as dg
from dagster_iceberg.config import IcebergCatalogConfig
from dagster_iceberg.io_manager.arrow import PyArrowIcebergIOManager

NAMESPACE = os.environ["OSM_ICEBERG_NAMESPACE"]


def _catalog_properties() -> dict[str, str]:
    return {
        "type": "rest",
        "uri": os.environ["OSM_ICEBERG_REST_URI"],
        "warehouse": os.environ["OSM_ICEBERG_WAREHOUSE"],
        "s3.endpoint": os.environ["OSM_S3_ENDPOINT"],
        "s3.access-key-id": os.environ["OSM_S3_ACCESS_KEY_ID"],
        "s3.secret-access-key": os.environ["OSM_S3_SECRET_ACCESS_KEY"],
    }


@dg.definitions
def resources() -> dg.Definitions:
    catalog_properties = _catalog_properties()
    return dg.Definitions(
        resources={
            "io_manager": PyArrowIcebergIOManager(
                name="rest_catalog",
                config=IcebergCatalogConfig(properties=catalog_properties),
                namespace=NAMESPACE,
            ),
        }
    )
