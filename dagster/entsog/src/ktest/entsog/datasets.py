"""ENTSOG datasets this code location can import: table schema and parser.

Records are taken as delivered, one row per record, with the API's field
names in snake case; empty strings become null. Fields the API adds later
are ignored until they are added here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pyarrow as pa


def _string(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return str(value)


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _integer(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _boolean(value: Any) -> bool | None:
    """Booleans come as true/false, 0/1 or "0"/"1"."""
    if value is None or value == "":
        return None
    if isinstance(value, str):
        return value.lower() in ("1", "true")
    return bool(value)


def _date(value: Any) -> date | None:
    """ISO 8601 date."""
    if value is None or value == "":
        return None
    return date.fromisoformat(value)


def _timestamp(value: Any) -> datetime | None:
    """ISO 8601 with offset."""
    if value is None or value == "":
        return None
    return datetime.fromisoformat(value)


@dataclass(frozen=True)
class Field:
    api_name: str
    column: str
    type: pa.DataType
    parse: Callable[[Any], Any]


def _schema(leading: list[pa.Field], fields: list[Field]) -> pa.Schema:
    return pa.schema(
        [
            *leading,
            *(pa.field(f.column, f.type) for f in fields),
            pa.field("fetched_at", pa.timestamp("us", tz="UTC"), False),
        ]
    )


def _parse(fields: list[Field], record: dict[str, Any]) -> dict[str, Any]:
    return {f.column: f.parse(record.get(f.api_name)) for f in fields}


def _snake(name: str) -> str:
    """camelCase to snake_case, for generated column names."""
    return "".join(f"_{c.lower()}" if c.isupper() else c for c in name)


def _string_field(api_name: str, column: str) -> Field:
    return Field(api_name, column, pa.string(), _string)


def _boolean_field(api_name: str, column: str) -> Field:
    return Field(api_name, column, pa.bool_(), _boolean)


def _date_field(api_name: str, column: str) -> Field:
    return Field(api_name, column, pa.date32(), _date)


def _timestamp_field(api_name: str, column: str) -> Field:
    return Field(api_name, column, pa.timestamp("us", tz="UTC"), _timestamp)


# --- operational data (endpoint operationaldatas) ---------------------------

# the same fields for all indicators (physical flow, nomination, allocation,
# capacities, interruptions); fields of other indicators stay null
_OPERATIONAL_FIELDS = [
    _string_field("indicator", "indicator"),
    _string_field("periodType", "period_type"),
    # start and end of the period in the operator's local time; for daily
    # values the operator's gas day, which does not start at 06:00 for all
    # operators
    _timestamp_field("periodFrom", "period_from"),
    _timestamp_field("periodTo", "period_to"),
    _string_field("operatorKey", "operator_key"),
    _string_field("tsoEicCode", "tso_eic_code"),
    _string_field("operatorLabel", "operator_label"),
    _string_field("pointKey", "point_key"),
    _string_field("pointLabel", "point_label"),
    _string_field("tsoItemIdentifier", "tso_item_identifier"),
    # entry / exit
    _string_field("directionKey", "direction_key"),
    _string_field("unit", "unit"),
    Field("value", "value", pa.float64(), _number),
    # Provisional / Confirmed
    _string_field("flowStatus", "flow_status"),
    # placeholder records of points without data for the indicator (value
    # null), repeated for every day; the period they apply from is
    # original_period_from
    _boolean_field("isNA", "is_na"),
    _timestamp_field("originalPeriodFrom", "original_period_from"),
    _boolean_field("isUnlimited", "is_unlimited"),
    _string_field("interruptionType", "interruption_type"),
    _string_field("restorationInformation", "restoration_information"),
    _string_field(
        "interruptionCalculationRemark", "interruption_calculation_remark"
    ),
    _string_field("capacityType", "capacity_type"),
    _string_field("capacityBookingStatus", "capacity_booking_status"),
    _boolean_field("isCamRelevant", "is_cam_relevant"),
    _boolean_field("isCmpRelevant", "is_cmp_relevant"),
    _string_field("bookingPlatformKey", "booking_platform_key"),
    _string_field("bookingPlatformLabel", "booking_platform_label"),
    _string_field("bookingPlatformURL", "booking_platform_url"),
    _string_field("pointType", "point_type"),
    Field("idPointType", "id_point_type", pa.int64(), _integer),
    _boolean_field("isArchived", "is_archived"),
    _string_field("itemRemarks", "item_remarks"),
    _string_field("generalRemarks", "general_remarks"),
    _timestamp_field("lastUpdateDateTime", "last_update_at"),
    # the API's record id
    _string_field("id", "record_id"),
]

OPERATIONAL_SCHEMA = _schema(
    # the requested day; the records of a daily query are the operators'
    # gas days starting on that date
    [pa.field("gas_day", pa.date32(), nullable=False)],
    _OPERATIONAL_FIELDS,
)


def parse_operational_day(
    records: list[dict[str, Any]], gas_day: date, validity_periods: bool
) -> list[dict[str, Any]]:
    """The records of a daily query as rows.

    Most indicators (flows, nominations, allocations) have one record per
    gas day, starting on the requested date. Capacities come as validity
    periods (`validity_periods`): a daily query returns the periods
    covering the requested day, which can span years; each row is then the
    value valid on that gas day.
    """
    day = gas_day.isoformat()
    rows = []
    for record in records:
        start, end = record["periodFrom"][:10], record["periodTo"][:10]
        if validity_periods:
            matches = start <= day < end
        else:
            matches = start == day
        if not matches:
            # placeholder records come twice at times (at the start of
            # their validity and on DST change days), the second one for
            # the next day; the next day's query returns it as well
            if record.get("isNA"):
                continue
            raise ValueError(
                f"requested gas day {gas_day}, got period"
                f" {record['periodFrom']} - {record['periodTo']}"
            )
        rows.append(
            {"gas_day": gas_day, **_parse(_OPERATIONAL_FIELDS, record)}
        )
    return rows


# --- snapshots of master data -----------------------------------------------


@dataclass(frozen=True)
class Snapshot:
    schema: pa.Schema
    fields: list[Field]


def parse_snapshot(
    snapshot: Snapshot, records: list[dict[str, Any]], snapshot_date: date
) -> list[dict[str, Any]]:
    return [
        {"snapshot_date": snapshot_date, **_parse(snapshot.fields, record)}
        for record in records
    ]


def _side_fields(side: str) -> list[Field]:
    """The fields of one side ("from" / "to") of an interconnection."""
    s = side
    return [
        _string_field(f"{s}SystemLabel", f"{s}_system_label"),
        # Transmission, Distribution, Storage, LNG Terminals, Production,
        # Final Consumers
        _string_field(
            f"{s}InfrastructureTypeLabel", f"{s}_infrastructure_type_label"
        ),
        _string_field(f"{s}CountryKey", f"{s}_country_key"),
        _string_field(f"{s}CountryLabel", f"{s}_country_label"),
        # balancing zone
        _string_field(f"{s}BzKey", f"{s}_bz_key"),
        _string_field(f"{s}BzLabel", f"{s}_bz_label"),
        _string_field(f"{s}BzLabelLong", f"{s}_bz_label_long"),
        _string_field(f"{s}OperatorKey", f"{s}_operator_key"),
        _string_field(f"{s}OperatorLabel", f"{s}_operator_label"),
        _string_field(f"{s}OperatorLongLabel", f"{s}_operator_long_label"),
        _string_field(f"{s}PointKey", f"{s}_point_key"),
        _string_field(f"{s}PointLabel", f"{s}_point_label"),
        _string_field(f"{s}TsoItemIdentifier", f"{s}_tso_item_identifier"),
        _string_field(f"{s}TsoPointLabel", f"{s}_tso_point_label"),
        _string_field(f"{s}DirectionKey", f"{s}_direction_key"),
        _boolean_field(f"{s}HasData", f"{s}_has_data"),
        _boolean_field(f"{s}IsCAM", f"{s}_is_cam"),
        _boolean_field(f"{s}IsCMP", f"{s}_is_cmp"),
        _string_field(f"{s}BookingPlatformKey", f"{s}_booking_platform_key"),
        _string_field(
            f"{s}BookingPlatformLabel", f"{s}_booking_platform_label"
        ),
        _string_field(f"{s}BookingPlatformURL", f"{s}_booking_platform_url"),
    ]


# one record per interconnection between two systems at a point; a flow
# record (operator_key, point_key, direction_key) matches the from side
# (exit) or the to side (entry)
_INTERCONNECTION_FIELDS = [
    # the API's record id, unique per snapshot
    _string_field("id", "record_id"),
    _string_field("pointKey", "point_key"),
    _string_field("pointLabel", "point_label"),
    _boolean_field("isSingleOperator", "is_single_operator"),
    # position on the platform's schematic map, not geographic
    Field("pointTpMapX", "point_tp_map_x", pa.float64(), _number),
    Field("pointTpMapY", "point_tp_map_y", pa.float64(), _number),
    *_side_fields("from"),
    *_side_fields("to"),
    _string_field("entryTpNeMoUsage", "entry_tp_ne_mo_usage"),
    _string_field("exitTpNeMoUsage", "exit_tp_ne_mo_usage"),
    _string_field("validFrom", "valid_from"),
    _string_field("validto", "valid_to"),
    _boolean_field("isInvalid", "is_invalid"),
    # as delivered, e.g. "Nov  6 2026  6:47PM"
    _string_field("lastUpdateDateTime", "last_update_date_time"),
]

# one record per operator, point, direction and adjacent operator
_OPERATOR_POINT_DIRECTION_FIELDS = [
    # the API's record id, unique per snapshot
    _string_field("id", "record_id"),
    _string_field("pointKey", "point_key"),
    _string_field("pointLabel", "point_label"),
    _string_field("operatorKey", "operator_key"),
    _string_field("tsoEicCode", "tso_eic_code"),
    _string_field("operatorLabel", "operator_label"),
    _string_field("directionKey", "direction_key"),
    _string_field("validFrom", "valid_from"),
    _string_field("validTo", "valid_to"),
    _boolean_field("hasData", "has_data"),
    _boolean_field("isVirtualizedCommercially", "is_virtualized_commercially"),
    _date_field(
        "virtualizedCommerciallySince", "virtualized_commercially_since"
    ),
    _boolean_field(
        "isVirtualizedOperationally", "is_virtualized_operationally"
    ),
    _date_field(
        "virtualizedOperationallySince", "virtualized_operationally_since"
    ),
    _string_field("virtualPointKey", "virtual_point_key"),
    _string_field("virtualPointLabel", "virtual_point_label"),
    # a point reported by two operators, or a pipeline inside another
    # operator's system: summing flows over such points counts gas twice
    _boolean_field("isPipeInPipe", "is_pipe_in_pipe"),
    _string_field("relatedOperators", "related_operators"),
    _string_field("relatedPoints", "related_points"),
    _string_field("pipeInPipeWithTsoKey", "pipe_in_pipe_with_tso_key"),
    _string_field("pipeInPipeWithTsoLabel", "pipe_in_pipe_with_tso_label"),
    _boolean_field("isDoubleReporting", "is_double_reporting"),
    _string_field(
        "doubleReportingWithTsoKey", "double_reporting_with_tso_key"
    ),
    _string_field(
        "doubleReportingWithTsoLabel", "double_reporting_with_tso_label"
    ),
    _string_field("tsoItemIdentifier", "tso_item_identifier"),
    _string_field("tpTsoItemLabel", "tp_tso_item_label"),
    _date_field("tpTsoValidFrom", "tp_tso_valid_from"),
    _date_field("tpTsoValidTo", "tp_tso_valid_to"),
    _string_field("tpTsoRemarks", "tp_tso_remarks"),
    Field(
        "tpTsoConversionFactor",
        "tp_tso_conversion_factor",
        pa.float64(),
        _number,
    ),
    _string_field(
        "tpRmkGridConversionFactorCapacityDefault",
        "tp_rmk_grid_conversion_factor_capacity_default",
    ),
    Field("tpTsoGCVMin", "tp_tso_gcv_min", pa.float64(), _number),
    Field("tpTsoGCVMax", "tp_tso_gcv_max", pa.float64(), _number),
    _string_field("tpTsoGCVRemarks", "tp_tso_gcv_remarks"),
    _string_field("tpTsoGCVUnit", "tp_tso_gcv_unit"),
    _string_field("tpTsoEntryExitType", "tp_tso_entry_exit_type"),
    *(
        field
        for product in (
            "multiAnnual",
            "annual",
            "halfAnnual",
            "quarterly",
            "monthly",
            "daily",
            "dayAhead",
        )
        for field in (
            _boolean_field(
                f"{product}ContractsIsAvailable",
                f"{_snake(product)}_contracts_is_available",
            ),
            _string_field(
                f"{product}ContractsRemarks",
                f"{_snake(product)}_contracts_remarks",
            ),
        )
    ),
    _string_field("availableContractsRemarks", "available_contracts_remarks"),
    _string_field("sentenceCMPUnsuccessful", "sentence_cmp_unsuccessful"),
    _string_field("sentenceCMPUnavailable", "sentence_cmp_unavailable"),
    _string_field("sentenceCMPAuction", "sentence_cmp_auction"),
    _string_field("sentenceCMPMadeAvailable", "sentence_cmp_made_available"),
    _boolean_field("isCAMRelevant", "is_cam_relevant"),
    _boolean_field("isCMPRelevant", "is_cmp_relevant"),
    _string_field("bookingPlatformKey", "booking_platform_key"),
    _string_field("bookingPlatformLabel", "booking_platform_label"),
    _string_field("bookingPlatformURL", "booking_platform_url"),
    # "Yes" / "No"
    _string_field("virtualReverseFlow", "virtual_reverse_flow"),
    _string_field("virtualReverseFlowRemark", "virtual_reverse_flow_remark"),
    _string_field("tSOCountry", "tso_country"),
    _string_field("tSOBalancingZone", "tso_balancing_zone"),
    _string_field("crossBorderPointType", "cross_border_point_type"),
    _string_field("eURelationship", "eu_relationship"),
    _string_field("connectedOperators", "connected_operators"),
    _string_field("adjacentTsoEic", "adjacent_tso_eic"),
    _string_field("adjacentOperatorKey", "adjacent_operator_key"),
    _string_field("adjacentCountry", "adjacent_country"),
    _string_field("adjacentZones", "adjacent_zones"),
    _string_field("pointType", "point_type"),
    Field("idPointType", "id_point_type", pa.int64(), _integer),
    _boolean_field("isInvalid", "is_invalid"),
    _timestamp_field("lastUpdateDateTime", "last_update_at"),
]

# one record per point
_CONNECTION_POINT_FIELDS = [
    _string_field("id", "record_id"),
    _string_field("pointKey", "point_key"),
    _string_field("pointLabel", "point_label"),
    _string_field("pointTooltip", "point_tooltip"),
    # "?" for some points
    _string_field("pointEicCode", "point_eic_code"),
    _boolean_field("isSingleOperator", "is_single_operator"),
    _string_field("controlPointType", "control_point_type"),
    # position on the platform's schematic map, not geographic
    Field("tpMapX", "tp_map_x", pa.float64(), _number),
    Field("tpMapY", "tp_map_y", pa.float64(), _number),
    _string_field("pointType", "point_type"),
    # Physical / Virtual
    _string_field("commercialType", "commercial_type"),
    _boolean_field("isImport", "is_import"),
    _string_field("importFromCountryKey", "import_from_country_key"),
    _string_field("importFromCountryLabel", "import_from_country_label"),
    _boolean_field("hasVirtualPoint", "has_virtual_point"),
    _string_field("virtualPointKey", "virtual_point_key"),
    _string_field("virtualPointLabel", "virtual_point_label"),
    _boolean_field("hasData", "has_data"),
    _boolean_field("isPlanned", "is_planned"),
    _boolean_field("isInterconnection", "is_interconnection"),
    # transmission, distribution, storage, LNG terminal, production, ...
    _string_field("infrastructureKey", "infrastructure_key"),
    _string_field("infrastructureLabel", "infrastructure_label"),
    _boolean_field("isCrossBorder", "is_cross_border"),
    _string_field("euCrossing", "eu_crossing"),
    _boolean_field("isInvalid", "is_invalid"),
    _boolean_field("isMacroPoint", "is_macro_point"),
    _boolean_field("isCAMRelevant", "is_cam_relevant"),
    _boolean_field("isCMPRelevant", "is_cmp_relevant"),
    _boolean_field("isPipeInPipe", "is_pipe_in_pipe"),
]

_SNAPSHOT_DATE = pa.field("snapshot_date", pa.date32(), nullable=False)

# by endpoint
SNAPSHOTS: dict[str, Snapshot] = {
    "interconnections": Snapshot(
        schema=_schema([_SNAPSHOT_DATE], _INTERCONNECTION_FIELDS),
        fields=_INTERCONNECTION_FIELDS,
    ),
    "operatorpointdirections": Snapshot(
        schema=_schema([_SNAPSHOT_DATE], _OPERATOR_POINT_DIRECTION_FIELDS),
        fields=_OPERATOR_POINT_DIRECTION_FIELDS,
    ),
    "connectionpoints": Snapshot(
        schema=_schema([_SNAPSHOT_DATE], _CONNECTION_POINT_FIELDS),
        fields=_CONNECTION_POINT_FIELDS,
    ),
}
