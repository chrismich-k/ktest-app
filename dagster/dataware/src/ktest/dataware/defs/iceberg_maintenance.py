"""Weekly maintenance of all Iceberg tables in the Trino catalog.

This is the only snapshot expiry: the import code locations used to run
pyiceberg's expire_snapshots per table, which only drops snapshots from the
table metadata and never deletes a file, so every data file, manifest and
manifest list ever written stayed in the bucket. Trino's table procedures do
delete them:

- optimize: merges small data files within a partition
- expire_snapshots: drops snapshots older than the retention and deletes the
  files no remaining snapshot references
- remove_orphan_files: deletes files older than the retention that no
  snapshot references, e.g. those left behind by pyiceberg's expiry

Files younger than the retention are kept, so writes running at the same
time are safe.
"""

import dagster as dg

from ktest.dataware.trino_resource import TrinoResource

TIMEZONE = "Europe/Berlin"


class IcebergMaintenanceConfig(dg.Config):
    # Trino's minimum unless iceberg.expire-snapshots.min-retention /
    # iceberg.remove-orphan-files.min-retention are lowered
    retention_threshold: str = "7d"
    optimize: bool = True
    exclude_schemas: list[str] = []


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


# same pool as the dbt models (dbt_dataware/defs.yaml): never rewrite or
# delete files while dbt replaces a table
@dg.op(pool="dataware_iceberg_writes")
def maintain_iceberg_tables(
    context: dg.OpExecutionContext,
    config: IcebergMaintenanceConfig,
    trino: TrinoResource,
) -> None:
    """optimize, expire_snapshots and remove_orphan_files on every table;
    a failing table is logged and the run fails at the end."""
    retention = config.retention_threshold
    failed: list[str] = []
    with trino.connect() as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT table_schema, table_name FROM information_schema.tables"
            " WHERE table_type = 'BASE TABLE'"
            # the connector's own metadata schemas hold no Iceberg tables
            # (system.iceberg_tables lists them)
            " AND table_schema NOT IN ('information_schema', 'system')"
            " ORDER BY table_schema, table_name"
        )
        tables = [
            (schema, table)
            for schema, table in cursor.fetchall()
            if schema not in config.exclude_schemas
        ]
        context.log.info(f"{len(tables)} tables")

        def count(schema: str, table: str, metadata_table: str) -> int:
            cursor.execute(
                f"SELECT count(*) FROM {_quote(schema)}"
                f".{_quote(f'{table}${metadata_table}')}"
            )
            return cursor.fetchone()[0]

        for schema, table in tables:
            name = f"{schema}.{table}"
            qualified = f"{_quote(schema)}.{_quote(table)}"
            procedures = [
                f"expire_snapshots(retention_threshold => '{retention}')",
                f"remove_orphan_files(retention_threshold => '{retention}')",
            ]
            if config.optimize:
                procedures.insert(0, "optimize")
            try:
                before = (
                    count(schema, table, "snapshots"),
                    count(schema, table, "files"),
                )
                for procedure in procedures:
                    cursor.execute(
                        f"ALTER TABLE {qualified} EXECUTE {procedure}"
                    )
                    cursor.fetchall()
                after = (
                    count(schema, table, "snapshots"),
                    count(schema, table, "files"),
                )
            except Exception as e:  # noqa: BLE001 - go on with the others
                context.log.error(f"{name}: {e}")
                failed.append(name)
                continue
            context.log.info(
                f"{name}: snapshots {before[0]} -> {after[0]},"
                f" data files {before[1]} -> {after[1]}"
            )

    if failed:
        raise dg.Failure(
            f"maintenance failed for {len(failed)} of {len(tables)} tables:"
            f" {', '.join(failed)}"
        )


@dg.job
def iceberg_maintenance_job():
    maintain_iceberg_tables()


# stopped by default: start it in the UI after a first manual run
iceberg_maintenance_schedule = dg.ScheduleDefinition(
    job=iceberg_maintenance_job,
    cron_schedule="0 5 * * 0",
    execution_timezone=TIMEZONE,
    default_status=dg.DefaultScheduleStatus.STOPPED,
)


@dg.definitions
def defs() -> dg.Definitions:
    return dg.Definitions(
        jobs=[iceberg_maintenance_job],
        schedules=[iceberg_maintenance_schedule],
    )
