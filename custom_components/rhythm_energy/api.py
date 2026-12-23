"""Client for the Rhythm Energy customer portal API."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any
from zoneinfo import ZoneInfo

from aiohttp import ClientError, ClientResponseError, ClientSession, ClientTimeout
from yarl import URL

BASE_URL = "https://api.gotrhythm.com/api/portal"
HEADERS = {"Accept": "application/json", "Brand": "rhythm"}
TIMEOUT = ClientTimeout(total=60)
TIME_ZONE = ZoneInfo("America/Chicago")


class RhythmError(Exception):
    """The API could not be reached or returned something unexpected."""


class RhythmAuthError(RhythmError):
    """The email or password was rejected."""


@dataclass(frozen=True, slots=True)
class Premise:
    """A service address on the account."""

    id: str
    address: str


@dataclass(frozen=True, slots=True)
class Customer:
    """The account holder and their premises."""

    id: str
    premises: list[Premise]


@dataclass(frozen=True, slots=True)
class HourlyRead:
    """Energy and money for the hour beginning at `start` (UTC)."""

    start: datetime
    consumption: float
    cost: float
    generation: float
    earned: float


@dataclass(frozen=True, slots=True)
class Usage:
    """Hourly reads, oldest first."""

    year: list[HourlyRead]
    bill_period: list[HourlyRead]


class RhythmClient:
    """Portal API client. Authentication lives in the session's cookies."""

    def __init__(self, session: ClientSession, email: str, password: str) -> None:
        """Initialize the client with a session that owns its cookie jar."""
        self._session = session
        self._email = email
        self._password = password

    async def login(self) -> None:
        """Start a portal session. Sessions last only minutes.

        Logging in returns a one-time URL, and opening it sets the session cookies.
        """
        try:
            async with self._session.post(
                f"{BASE_URL}/authn/login",
                headers=HEADERS,
                timeout=TIMEOUT,
                json={
                    "email": self._email,
                    "password": self._password,
                    "redirect_path": "/home",
                },
            ) as response:
                if response.status == HTTPStatus.UNAUTHORIZED:
                    raise RhythmAuthError("Invalid credentials")
                response.raise_for_status()
                token_url = URL(
                    (await response.json())["login_via_token_url"], encoded=True
                )
            async with self._session.get(token_url, timeout=TIMEOUT) as response:
                response.raise_for_status()
        except (ClientError, TimeoutError, KeyError, TypeError, ValueError) as err:
            raise RhythmError(f"Login failed: {_describe(err)}") from None

    async def get_customer(self) -> Customer:
        """Return the logged-in customer."""
        data = await self._get("customers/me")
        try:
            return Customer(
                id=str(data["id"]),
                premises=[
                    Premise(
                        id=str(premise["id"]),
                        address=premise["service_address"]["delivery_line_1"],
                    )
                    for premise in data["premises"]
                ],
            )
        except (KeyError, TypeError) as err:
            raise RhythmError(f"Unexpected customer response: {err!r}") from err

    async def get_usage(self, premise_id: str) -> Usage:
        """Return up to a year of hourly usage."""
        data = await self._get(f"premises/{premise_id}/kwh-usage-summary")
        try:
            return Usage(
                year=parse_reads(data["one_year_data"]),
                bill_period=parse_reads(data["bill_period_data"]),
            )
        except (KeyError, TypeError, ValueError) as err:
            raise RhythmError(f"Unexpected usage response: {err!r}") from err

    async def _get(self, path: str) -> Any:
        try:
            async with self._session.get(
                f"{BASE_URL}/{path}", headers=HEADERS, timeout=TIMEOUT
            ) as response:
                response.raise_for_status()
                return await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise RhythmError(f"Request failed: {_describe(err)}") from None


def _describe(err: Exception) -> str:
    """Describe an error without its URL, which can hold a login token."""
    if isinstance(err, ClientResponseError):
        return f"HTTP {err.status}"
    return type(err).__name__


def parse_reads(rows: Iterable[dict[str, Any]]) -> list[HourlyRead]:
    """Convert API rows, stamped in naive Texas time, to UTC reads.

    When DST ends the API folds both 1 AM hours into one row, so it is split
    evenly between them. When DST starts it adds an empty row for the skipped
    2 AM hour, which lands on 3 AM and is merged into it.
    """
    totals: dict[datetime, list[float]] = {}
    for row in rows:
        local = datetime.fromisoformat(row["datetime"]).replace(tzinfo=TIME_ZONE)
        first = local.astimezone(UTC)
        second = local.replace(fold=1).astimezone(UTC)
        starts = [first, second] if first < second else [first]

        consumption = _number(row["consumption_kwh"])
        generation = _number(row["generation_kwh"])
        # The API's own cost fields are rounded to the cent for every hour.
        values = (
            consumption,
            consumption * _number(row["consumption_rate"]),
            generation,
            generation * _number(row["generation_rate"]),
        )
        for start in starts:
            total = totals.setdefault(start, [0.0] * len(values))
            for index, value in enumerate(values):
                total[index] += value / len(starts)
    return [HourlyRead(start, *totals[start]) for start in sorted(totals)]


def _number(value: str | None) -> float:
    return float(value) if value is not None else 0.0
