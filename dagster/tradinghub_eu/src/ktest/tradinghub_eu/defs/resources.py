import os

import dagster as dg
import pyarrow as pa
from dagster_iceberg.config import IcebergCatalogConfig
from dagster_iceberg.io_manager.arrow import PyArrowIcebergIOManager
from pyiceberg.catalog import Catalog, load_catalog
from pyiceberg.expressions import BooleanExpression

# Must be imported (and thus applied) before any Iceberg write happens -
# see the module docstring in iceberg_io_manager.py for why.
from ktest.tradinghub_eu import (
    iceberg_io_manager as _iceberg_io_manager_patch,  # noqa: F401
)

NAMESPACE = os.environ["TRADINGHUB_EU_ICEBERG_NAMESPACE"]


def _catalog_properties() -> dict[str, str]:
    return {
        "type": "rest",
        "uri": os.environ["TRADINGHUB_EU_ICEBERG_REST_URI"],
        "warehouse": os.environ["TRADINGHUB_EU_ICEBERG_WAREHOUSE"],
        "s3.endpoint": os.environ["TRADINGHUB_EU_S3_ENDPOINT"],
        "s3.access-key-id": os.environ["TRADINGHUB_EU_S3_ACCESS_KEY_ID"],
        "s3.secret-access-key": os.environ[
            "TRADINGHUB_EU_S3_SECRET_ACCESS_KEY"
        ],
    }


class IcebergCatalogResource(dg.ConfigurableResource):
    """Direct catalog access for tradinghub_eu's Iceberg tables next to the
    IOManager: reading a partition's current rows (see
    ``components/tradinghub_eu_market_data_component.py``). Reuses the same
    REST catalog the IOManager writes through. Snapshot expiry and file
    cleanup are done by the weekly Trino maintenance in code location
    ``dataware``.
    """

    catalog_properties: dict[str, str]
    namespace: str

    def _catalog(self) -> Catalog:
        return load_catalog("rest_catalog", **self.catalog_properties)

    def read_rows(
        self, table_name: str, row_filter: BooleanExpression
    ) -> pa.Table | None:
        """The table's rows matching the filter, None if the table does not
        exist yet. Used to skip writes that would not change anything."""
        identifier = f"{self.namespace}.{table_name}"
        catalog = self._catalog()
        if not catalog.table_exists(identifier):
            return None
        return (
            catalog.load_table(identifier)
            .scan(row_filter=row_filter)
            .to_arrow()
        )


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
            "iceberg_catalog": IcebergCatalogResource(
                catalog_properties=catalog_properties,
                namespace=NAMESPACE,
            ),
        }
    )
