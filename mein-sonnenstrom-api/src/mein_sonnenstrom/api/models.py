"""Tables. Every change needs an Alembic migration (see README.md)."""

import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    REAL,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    MetaData,
    Numeric,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)

from mein_sonnenstrom.api.locations import Location, locate


class Base(DeclarativeBase):
    # fixed constraint names, so that migrations can refer to them
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": (
                "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"
            ),
            "pk": "pk_%(table_name)s",
        }
    )


class PvSystem(Base):
    """A PV system as its owner describes it."""

    __tablename__ = "pv_system"
    __table_args__ = (
        CheckConstraint("inverter_power_kw > 0", name="inverter_power"),
        CheckConstraint(
            "(latitude IS NULL) = (longitude IS NULL)", name="coordinates"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    # "sub" of the Keycloak user
    owner_sub: Mapped[str] = mapped_column(index=True)
    name: Mapped[str]
    postal_code: Mapped[str | None]
    # AGS; needed if the postcode area has several municipalities
    municipality_key: Mapped[str | None]
    # only if the owner entered them, see locations.py
    latitude: Mapped[float | None] = mapped_column(
        Numeric(4, 2, asdecimal=False)
    )
    longitude: Mapped[float | None] = mapped_column(
        Numeric(4, 2, asdecimal=False)
    )
    commissioned_on: Mapped[date | None]
    # sum of the inverters' rated AC power
    inverter_power_kw: Mapped[float | None] = mapped_column(
        Numeric(10, 3, asdecimal=False)
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    arrays: Mapped[list["PvArray"]] = relationship(
        order_by="PvArray.position",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    @property
    def location(self) -> Location | None:
        return locate(
            self.postal_code,
            self.municipality_key,
            self.latitude,
            self.longitude,
        )

    @property
    def mastr_units(self) -> list["MastrUnit"]:
        """Units the arrays are linked to, in the order of the arrays."""
        units = (array.mastr_unit for array in self.arrays)
        return list(dict.fromkeys(unit for unit in units if unit))


class PvArray(Base):
    """Modules of a PV system with the same tilt and azimuth."""

    __tablename__ = "pv_array"
    __table_args__ = (
        CheckConstraint("peak_power_kwp > 0", name="peak_power"),
        CheckConstraint("tilt_deg BETWEEN 0 AND 90", name="tilt"),
        CheckConstraint(
            "azimuth_deg >= 0 AND azimuth_deg < 360", name="azimuth"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    pv_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pv_system.id", ondelete="CASCADE"), index=True
    )
    # unit in the MaStR these modules are registered with, if known
    mastr_number: Mapped[str | None] = mapped_column(
        ForeignKey("mastr_unit.mastr_number"), index=True
    )
    # order in the owner's list
    position: Mapped[int]
    name: Mapped[str]
    # sum of the modules' rated DC power
    peak_power_kwp: Mapped[float] = mapped_column(
        Numeric(10, 3, asdecimal=False)
    )
    # 0 = horizontal, 90 = vertical
    tilt_deg: Mapped[float | None] = mapped_column(
        Numeric(4, 1, asdecimal=False)
    )
    # compass direction the modules face: 0 = north, 90 = east, 180 = south
    azimuth_deg: Mapped[float | None] = mapped_column(
        Numeric(4, 1, asdecimal=False)
    )

    mastr_unit: Mapped["MastrUnit | None"] = relationship(lazy="selectin")


class MastrUnit(Base):
    """Last known public data of a solar unit in the MaStR, not owned by
    any user. Columns as in mastr.Unit."""

    __tablename__ = "mastr_unit"

    mastr_number: Mapped[str] = mapped_column(primary_key=True)
    changed_on: Mapped[date | None]
    operating_status: Mapped[str | None]
    postal_code: Mapped[str | None]
    commissioned_on: Mapped[date | None]
    gross_power_kwp: Mapped[float] = mapped_column(
        Numeric(12, 3, asdecimal=False)
    )
    net_power_kw: Mapped[float | None] = mapped_column(
        Numeric(12, 3, asdecimal=False)
    )
    inverter_power_kw: Mapped[float | None] = mapped_column(
        Numeric(12, 3, asdecimal=False)
    )
    module_count: Mapped[int | None]
    main_direction: Mapped[str | None]
    main_tilt: Mapped[str | None]
    secondary_direction: Mapped[str | None]
    secondary_tilt: Mapped[str | None]
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Meter(StrEnum):
    # everything the PV system has produced
    PRODUCTION = "production"
    # the part of it that went into the grid
    FEED_IN = "feed_in"
    # what the household took from the grid
    GRID_IMPORT = "grid_import"
    # what went into the battery and came out of it, if there is one
    BATTERY_CHARGE = "battery_charge"
    BATTERY_DISCHARGE = "battery_discharge"


class MeterReading(Base):
    """State of one of a PV system's energy meters at a point in time."""

    __tablename__ = "meter_reading"
    __table_args__ = (
        CheckConstraint(
            "meter IN ('production', 'feed_in', 'grid_import',"
            " 'battery_charge', 'battery_discharge')",
            name="meter",
        ),
        CheckConstraint("energy_kwh >= 0", name="energy"),
        # also the index for reading a PV system's meters in order
        UniqueConstraint("pv_system_id", "meter", "read_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    pv_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pv_system.id", ondelete="CASCADE")
    )
    # a Meter
    meter: Mapped[str]
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # total since the meter started
    energy_kwh: Mapped[float] = mapped_column(Numeric(12, 3, asdecimal=False))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Consumer(Base):
    """Something in the household with a meter of its own, e.g. a metering
    plug, see consumers.py."""

    __tablename__ = "consumer"
    __table_args__ = (UniqueConstraint("pv_system_id", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    pv_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pv_system.id", ondelete="CASCADE")
    )
    # as the device sends it
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ConsumerReading(Base):
    """State of a consumer's meter, which may start again at zero."""

    __tablename__ = "consumer_reading"
    __table_args__ = (CheckConstraint("energy_kwh >= 0", name="energy"),)

    consumer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consumer.id", ondelete="CASCADE"), primary_key=True
    )
    read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )
    energy_kwh: Mapped[float] = mapped_column(Numeric(12, 3, asdecimal=False))


class ElectricityPrice(Base):
    """What electricity from the grid costs from a day on, until the next
    price starts, see electricity_prices.py."""

    __tablename__ = "electricity_price"
    __table_args__ = (
        CheckConstraint(
            "energy_price_ct >= 0 AND base_price_eur_per_year >= 0",
            name="prices",
        ),
    )

    pv_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pv_system.id", ondelete="CASCADE"), primary_key=True
    )
    valid_from: Mapped[date] = mapped_column(primary_key=True)
    energy_price_ct: Mapped[float] = mapped_column(
        Numeric(6, 3, asdecimal=False)
    )
    base_price_eur_per_year: Mapped[float] = mapped_column(
        Numeric(7, 2, asdecimal=False)
    )


class FeedInTariff(Base):
    """What is paid for energy fed in from a day on, until the next tariff
    starts, see feed_in_tariffs.py."""

    __tablename__ = "feed_in_tariff"
    __table_args__ = (
        CheckConstraint("energy_price_ct >= 0", name="price"),
        CheckConstraint("own_use_price_ct >= 0", name="own_use_price"),
    )

    pv_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pv_system.id", ondelete="CASCADE"), primary_key=True
    )
    valid_from: Mapped[date] = mapped_column(primary_key=True)
    energy_price_ct: Mapped[float] = mapped_column(
        Numeric(6, 3, asdecimal=False)
    )
    # for energy not fed in; only PV systems of 2009 to March 2012 get it
    own_use_price_ct: Mapped[float | None] = mapped_column(
        Numeric(6, 3, asdecimal=False)
    )


class DeviceKey(Base):
    """Lets a device add readings to a PV system, see device_keys.py."""

    __tablename__ = "device_key"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    pv_system_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pv_system.id", ondelete="CASCADE"), index=True
    )
    # which device it is, as the owner calls it
    name: Mapped[str] = mapped_column(server_default="Gerät")
    # SHA-256, hexadecimal
    key_hash: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )


class WeatherLocation(Base):
    """Where weather is needed: the location of at least one PV system
    (see update_weather.py), without saying whose."""

    __tablename__ = "weather_location"
    __table_args__ = (UniqueConstraint("latitude", "longitude"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    latitude: Mapped[float] = mapped_column(Numeric(4, 2, asdecimal=False))
    longitude: Mapped[float] = mapped_column(Numeric(4, 2, asdecimal=False))
    forecast_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )


class WeatherSeries(Base):
    """Which days (UTC) of a historical source are loaded."""

    __tablename__ = "weather_series"

    location_id: Mapped[int] = mapped_column(
        ForeignKey("weather_location.id", ondelete="CASCADE"),
        primary_key=True,
    )
    # an open_meteo.Source
    source: Mapped[str] = mapped_column(primary_key=True)
    first_day: Mapped[date]
    last_day: Mapped[date]


class WeatherHour(Base):
    """Columns as in open_meteo.Hour."""

    __tablename__ = "weather_hour"

    location_id: Mapped[int] = mapped_column(
        ForeignKey("weather_location.id", ondelete="CASCADE"),
        primary_key=True,
    )
    # an open_meteo.Source
    source: Mapped[str] = mapped_column(primary_key=True)
    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )
    global_horizontal: Mapped[float] = mapped_column(REAL)
    direct_normal: Mapped[float] = mapped_column(REAL)
    diffuse_horizontal: Mapped[float] = mapped_column(REAL)
    temperature: Mapped[float] = mapped_column(REAL)
    wind_speed: Mapped[float] = mapped_column(REAL)
