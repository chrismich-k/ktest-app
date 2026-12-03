import os

import dagster as dg
from dagster_iceberg.config import IcebergCatalogConfig
from dagster_iceberg.io_manager.arrow import PyArrowIcebergIOManager

from ktest.dataware.trino_resource import TrinoResource


@dg.definitions
def resources() -> dg.Definitions:
    return dg.Definitions(
        resources={
            "io_manager": PyArrowIcebergIOManager(
                name="rest_catalog",
                config=IcebergCatalogConfig(
                    properties={
                        "type": "rest",
                        "uri": os.environ["DATAWARE_ICEBERG_REST_URI"],
                        "warehouse": os.environ["DATAWARE_ICEBERG_WAREHOUSE"],
                        "s3.endpoint": os.environ["DATAWARE_S3_ENDPOINT"],
                        "s3.access-key-id": os.environ[
                            "DATAWARE_S3_ACCESS_KEY_ID"
                        ],
                        "s3.secret-access-key": os.environ[
                            "DATAWARE_S3_SECRET_ACCESS_KEY"
                        ],
                    }
                ),
                namespace=os.environ["DATAWARE_ICEBERG_NAMESPACE"],
            ),
            # same connection settings as dbt (dbt/profiles.yml)
            "trino": TrinoResource(
                host=os.environ["DATAWARE_TRINO_HOST"],
                port=int(os.environ["DATAWARE_TRINO_PORT"]),
                http_scheme=os.environ["DATAWARE_TRINO_HTTP_SCHEME"],
                auth_method=os.environ["DATAWARE_TRINO_AUTH_METHOD"],
                user=os.environ["DATAWARE_TRINO_USER"],
                password=os.environ["DATAWARE_TRINO_PASSWORD"],
                catalog=os.environ["DATAWARE_TRINO_CATALOG"],
            ),
        }
    )
