"""Client for the web service (SOAP) of the Marktstammdatenregister (MaStR).

Only reads solar units ("Einheit", SEE...) and only passes on the fields of
`Unit`. That is a privacy boundary, not a convenience: for units of its own
market actor the key also sees non-public fields such as the address, and
everybody who knows a unit's number can look it up here.

Docs: https://www.marktstammdatenregister.de/MaStRHilfe/subpages/webdienst.html
"""

import logging
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date

log = logging.getLogger(__name__)

# base URL of the SOAP 1.1 endpoints
URL = os.environ["MEIN_SONNENSTROM_API_MASTR_URL"]
KEY = os.environ["MEIN_SONNENSTROM_API_MASTR_KEY"]
# MaStR number of the market actor the key's user is assigned to
ACTOR = os.environ["MEIN_SONNENSTROM_API_MASTR_ACTOR"]

TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 1_000_000
QUOTA_PAUSE_SECONDS = 3600

_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
_TYPES = "https://www.marktstammdatenregister.de/Services/Public/1_2/Modelle"

NOT_FOUND = {"EinheitNichtGefunden", "NichtGefunden", "EinheitTypFalsch"}
QUOTA = {"QuotaUeberschritten", "ToManyRequests"}
DENIED = "ZugriffVerweigert"


class MastrUnavailable(Exception):
    """No answer for now: outage, quota used up or key rejected."""


@dataclass(frozen=True)
class Unit:
    """Public data of a solar unit; categories as named by the MaStR."""

    mastr_number: str
    # last change in the MaStR
    changed_on: date | None
    operating_status: str | None
    postal_code: str | None
    commissioned_on: date | None
    gross_power_kwp: float
    net_power_kw: float | None
    inverter_power_kw: float | None
    module_count: int | None
    main_direction: str | None
    main_tilt: str | None
    secondary_direction: str | None
    secondary_tilt: str | None


class _Fault(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# Until when (time.monotonic) not to ask at all. The MaStR blocks an IP
# address for 24 hours after ten wrong keys in a row, so a rejected key
# stops all requests until the restart that comes with a new key.
_paused_until = 0.0
_lock = threading.Lock()


def _pause(seconds: float) -> None:
    global _paused_until
    with _lock:
        _paused_until = max(_paused_until, time.monotonic() + seconds)


def _call(service: str, operation: str, **parameters: str) -> ET.Element:
    envelope = ET.Element(f"{{{_SOAP}}}Envelope")
    body = ET.SubElement(envelope, f"{{{_SOAP}}}Body")
    request = ET.SubElement(body, f"{{{_TYPES}/{service}}}{operation}Request")
    for name, value in parameters.items():
        ET.SubElement(request, f"{{{_TYPES}}}{name}").text = value

    http_request = urllib.request.Request(
        f"{URL}/{service}",
        data=ET.tostring(envelope, encoding="utf-8", xml_declaration=True),
        headers={
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": f'"{operation}"',
        },
    )
    try:
        with urllib.request.urlopen(
            http_request, timeout=TIMEOUT_SECONDS
        ) as response:
            content = response.read(MAX_RESPONSE_BYTES)
    except urllib.error.HTTPError as e:
        # SOAP faults come with status 4xx/5xx
        content = e.read(MAX_RESPONSE_BYTES)
        if b"Fault" not in content:
            if e.code in (401, 403):
                raise _Fault(DENIED) from e
            raise MastrUnavailable(f"HTTP status {e.code}") from e
    except OSError as e:
        raise MastrUnavailable(type(e).__name__) from e

    try:
        root = ET.fromstring(content)
    except ET.ParseError as e:
        raise MastrUnavailable("answer is not XML") from e
    if root.find(f".//{{{_SOAP}}}Fault") is not None:
        # "s:Receiver.EinheitNichtGefunden" -> "EinheitNichtGefunden"
        code = root.findtext(".//faultcode", "")
        raise _Fault(re.split(r"[.:]", code.strip())[-1])
    answer = root.find(f".//{{{_TYPES}/{service}}}{operation}Response")
    if answer is None:
        raise MastrUnavailable("unexpected answer")
    return answer


def _key_is_rejected() -> bool:
    try:
        _call("Common", "GetLokaleUhrzeitMitAuthentifizierung", apiKey=KEY)
    except _Fault as e:
        return e.code.startswith(DENIED)
    return False


def _parse(number: str, answer: ET.Element) -> Unit:
    def text(name: str) -> str | None:
        value = (answer.findtext(f"{{{_TYPES}}}{name}") or "").strip()
        # "None" is the MaStR's own word for a category without a value
        return None if value in ("", "None") else value

    def number_of(name: str) -> float | None:
        value = text(name)
        return None if value is None else float(value)

    def date_of(name: str) -> date | None:
        # dates can come with a time or time zone; only the day matters
        value = text(name)
        return None if value is None else date.fromisoformat(value[:10])

    gross = number_of("Bruttoleistung")
    if gross is None:
        raise ValueError("no Bruttoleistung")
    modules = text("AnzahlModule")
    return Unit(
        mastr_number=number,
        changed_on=date_of("DatumLetzteAktualisierung"),
        operating_status=text("EinheitBetriebsstatus"),
        postal_code=text("Postleitzahl"),
        commissioned_on=date_of("Inbetriebnahmedatum"),
        gross_power_kwp=gross,
        net_power_kw=number_of("Nettonennleistung"),
        # lower case initial: as in the MaStR's schema
        inverter_power_kw=number_of("zugeordneteWirkleistungWechselrichter"),
        module_count=None if modules is None else int(modules),
        main_direction=text("Hauptausrichtung"),
        main_tilt=text("HauptausrichtungNeigungswinkel"),
        secondary_direction=text("Nebenausrichtung"),
        secondary_tilt=text("NebenausrichtungNeigungswinkel"),
    )


def fetch_unit(number: str) -> Unit | None:
    """The solar unit with this number, None if there is none to be seen."""
    if time.monotonic() < _paused_until:
        raise MastrUnavailable("paused")
    try:
        answer = _call(
            "Anlage",
            "GetEinheitSolar",
            apiKey=KEY,
            marktakteurMastrNummer=ACTOR,
            einheitMastrNummer=number,
        )
    except _Fault as e:
        if e.code in NOT_FOUND:
            return None
        if e.code in QUOTA:
            log.error("MaStR: %s, pausing for an hour", e.code)
            _pause(QUOTA_PAUSE_SECONDS)
        elif e.code.startswith(DENIED):
            # wrong key, or just this unit? Asking also ends a row of
            # rejections if the key is fine.
            if _key_is_rejected():
                log.error("MaStR rejects the key, not asking again")
                _pause(math.inf)
            elif e.code == DENIED:
                return None
            else:
                log.error("MaStR: %s, check the market actor", e.code)
        else:
            log.error("MaStR: fault %s", e.code)
        raise MastrUnavailable(e.code) from e
    if answer.findtext(f"{{{_TYPES}}}Ergebniscode") == "KeineDatenVorhanden":
        return None
    try:
        return _parse(number, answer)
    except ValueError as e:
        # without the details: they could quote non-public data
        log.error("MaStR: unexpected content for %s", number)
        raise MastrUnavailable("unexpected content") from e
