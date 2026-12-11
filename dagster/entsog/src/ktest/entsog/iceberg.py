"""Direct pyiceberg writes instead of dagster-iceberg's IO manager.

dagster-iceberg derives the table's partition spec from the length of the
Dagster partition window (daily partitions -> day(column)), which would
mean one small Iceberg partition per day here. Writing directly keeps daily
Dagster partitions on tables partitioned by year.
"""

import time

import dagster as dg
import pyarrow as pa
from pyiceberg.catalog import Catalog, load_catalog
from pyiceberg.exceptions import CommitFailedException
from pyiceberg.expressions import BooleanExpression
from pyiceberg.table import Table, TableProperties
from pyiceberg.transforms import YearTransform

COMMIT_ATTEMPTS = 4


class IcebergTablesResource(dg.ConfigurableResource):
    catalog_properties: dict[str, str]
    namespace: str

    def _catalog(self) -> Catalog:
        return load_catalog("rest_catalog", **self.catalog_properties)

    def _table(
        self,
        catalog: Catalog,
        table_name: str,
        schema: pa.Schema,
        year_column: str,
    ) -> Table:
        """The table, created partitioned by year(year_column) if missing;
        columns added to the schema are added to the table."""
        identifier = f"{self.namespace}.{table_name}"
        if catalog.table_exists(identifier):
            table = catalog.load_table(identifier)
            with table.update_schema() as update:
                update.union_by_name(schema)
            return table
        # delete-after-commit: every commit deletes the metadata.json files
        # that drop out of the metadata log (100 versions by default)
        # instead of leaving them in the bucket for good
        with catalog.create_table_transaction(
            identifier,
            schema,
            properties={
                TableProperties.METADATA_DELETE_AFTER_COMMIT_ENABLED: "true"
            },
        ) as txn:
            with txn.update_spec() as update:
                update.add_field(
                    year_column, YearTransform(), f"{year_column}_year"
                )
        return catalog.load_table(identifier)

    def overwrite(
        self,
        table_name: str,
        data: pa.Table,
        overwrite_filter: BooleanExpression,
        snapshot_properties: dict[str, str],
        year_column: str,
    ) -> None:
        """Replaces the rows matching the filter by `data` in one commit."""
        table = self._table(
            self._catalog(), table_name, data.schema, year_column
        )
        for attempt in range(1, COMMIT_ATTEMPTS + 1):
            try:
                table.overwrite(
                    data,
                    overwrite_filter=overwrite_filter,
                    snapshot_properties=snapshot_properties,
                )
                return
            except CommitFailedException:
                if attempt == COMMIT_ATTEMPTS:
                    raise
                time.sleep(2**attempt)
                table.refresh()
