"""Deleting all data leaves no row of the user and touches no other user."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from test_access import BODIES, READINGS, SYSTEMS, Owned

from mein_sonnenstrom.api import db
from mein_sonnenstrom.api.models import Base

# weather and MaStR units belong to nobody
OF_NOBODY = {
    "mastr_unit",
    "weather_location",
    "weather_series",
    "weather_hour",
}


def rows() -> dict[str, int]:
    """All other tables, so a new one is noticed here."""
    with db.engine.connect() as connection:
        return {
            name: connection.scalar(select(func.count()).select_from(table))
            or 0
            for name, table in Base.metadata.tables.items()
            if name not in OF_NOBODY
        }


def test_deletes_everything_of_the_user_only(
    owner: TestClient, stranger: TestClient, anonymous: TestClient
) -> None:
    other = Owned(stranger)
    others, before = other.state(), rows()
    first = Owned(owner)
    Owned(owner)
    # otherwise nothing would show that a table is emptied
    assert all(rows()[name] > count for name, count in before.items())

    assert owner.delete(SYSTEMS).status_code == 204
    assert rows() == before
    assert other.state() == others
    assert owner.get(SYSTEMS).json() == []
    # the device cannot send any more
    sent = anonymous.post(
        "/api/device/meter-readings",
        headers={"Authorization": f"Bearer {first.device_key}"},
        json=BODIES["POST", READINGS],
    )
    assert sent.status_code == 401
    # the login stays, and without data it is no error either
    assert owner.get("/api/me").status_code == 200
    assert owner.delete(SYSTEMS).status_code == 204
    Owned(owner)
