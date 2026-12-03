#!/usr/bin/env python

# Outputs torrent links for random.org pregenerated file archive

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Generator

from argparse import ArgumentParser, ArgumentTypeError
from calendar import Month as Months
from datetime import UTC, date, datetime, timedelta
from sys import exit, stderr
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

SEPARATOR = "-"
BRIEF_DATE_FORMAT = f"%Y{SEPARATOR}%m"
FULL_DATE_FORMAT = f"{BRIEF_DATE_FORMAT}{SEPARATOR}%d"
DEFAULT_TIME = dict(hour=0, minute=0, second=0, microsecond=0)

FIRST_DAY_OF_MONTH = 1
RANDOMORG_START = datetime(2006, 3, FIRST_DAY_OF_MONTH, tzinfo=UTC)

LINK_TEMPLATE = "https://archive.random.org/download?file={}-bin.torrent"

ERROR_INCORRECT_START_DATE = 1
ERROR_INCORRECT_ZONEINFO = 2


def to_date(year_and_month: str) -> datetime:
    try:
        year_month_day = f"{year_and_month}{SEPARATOR}{FIRST_DAY_OF_MONTH:02d}"
        date_obj = date.strptime(year_month_day, FULL_DATE_FORMAT)
        datetime_utc = datetime(date_obj.year, date_obj.month, date_obj.day, tzinfo=UTC)
        return datetime_utc
    except ValueError as exc:
        raise ArgumentTypeError(
            f'Invalid date format: "{year_and_month}". Use YYYY{SEPARATOR}MM format.'
        ) from exc


def convert_to_utc(dt: datetime) -> datetime:
    result_utc: datetime = datetime.fromtimestamp(dt.timestamp(), tz=UTC)
    return result_utc


def torrent_should_be_available(zoneinfo: ZoneInfo, given_date_utc: datetime) -> bool:
    now_local = datetime.now(tz=zoneinfo)
    now_utc = convert_to_utc(now_local)

    previous_month_utc: datetime = get_previous_month(now_utc)

    return given_date_utc <= previous_month_utc


def validate_date(zoneinfo: ZoneInfo, given_date: datetime) -> None:
    if not torrent_should_be_available(zoneinfo, given_date):
        raise ValueError(f"Torrent for {given_date.strftime(BRIEF_DATE_FORMAT)} is not yet available.")


def exit_if_date_incorrect(zoneinfo: ZoneInfo, start_date_utc: datetime) -> None:
    try:
        start_date_utc: datetime = args.start_date
        validate_date(zoneinfo, start_date_utc)
    except ValueError as exc:
        print(exc, file=stderr)
        exit(ERROR_INCORRECT_START_DATE)


def exit_if_zoneinfo_incorrect(exc: ZoneInfoNotFoundError) -> None:
    print(exc, file=stderr)
    exit(ERROR_INCORRECT_ZONEINFO)


def get_previous_month(reference: datetime) -> datetime:
    delta = timedelta(days=reference.day)
    previous_month = reference - delta
    previous_month = previous_month.replace(day=FIRST_DAY_OF_MONTH, **DEFAULT_TIME)

    return previous_month


def get_end_date(zoneinfo: ZoneInfo) -> datetime:
    now_local = datetime.now(tz=zoneinfo)
    now_utc = convert_to_utc(now_local)
    end_date: datetime = get_previous_month(now_utc)

    return end_date


def downloadable_dates(start_date: datetime, end_date: datetime) -> Generator[datetime]:
    start_date = max(start_date, RANDOMORG_START)

    start_year = start_date.year
    end_year = end_date.year

    all_dates = (
        datetime(year, month, FIRST_DAY_OF_MONTH, **DEFAULT_TIME, tzinfo=UTC)
        for year in range(start_year, end_year + 1)
        for month in Months
    )

    dates_since_start_date = filter(lambda date: date >= start_date, all_dates)

    dates_until_end = filter(lambda date: date <= end_date, dates_since_start_date)

    yield from dates_until_end


def dates_to_download(
    zoneinfo: ZoneInfo, start_date: datetime, end_date: datetime | None = None
) -> Generator[datetime]:
    if end_date is None:
        end_date = get_end_date(zoneinfo)

    yield from downloadable_dates(start_date, end_date)


def torrent_link(some_date: datetime) -> str:
    year_and_month: str = some_date.strftime(BRIEF_DATE_FORMAT)
    return LINK_TEMPLATE.format(year_and_month)


if __name__ == "__main__":
    parser = ArgumentParser(
        prog="random-org-torrent-links",
        description="Outputs torrent links for random.org pregenerated file archive",
    )
    parser.add_argument(
        "-d",
        "--debug",
        action="store_true",
        help="output debugging information",
    )
    parser.add_argument(
        "-z",
        "--zoneinfo",
        type=ZoneInfo,
        default=UTC,
        help="your local timezone as zoneinfo, e.g. Europe/Berlin",
    )
    parser.add_argument(
        "start_date",
        type=to_date,
        nargs="?",
        default=RANDOMORG_START.strftime(BRIEF_DATE_FORMAT),
        help="date with which you would like to start (default: %(default)s)",
    )

    try:
        args = parser.parse_args()
    except ZoneInfoNotFoundError as err:
        exit_if_zoneinfo_incorrect(err)

    start_date_utc: datetime = args.start_date
    zoneinfo: ZoneInfo = args.zoneinfo
    debug: bool = args.debug

    exit_if_date_incorrect(zoneinfo, start_date_utc)

    if debug:
        now_local = datetime.now(tz=zoneinfo)
        now_utc = convert_to_utc(now_local)
        print("DEBUG:", "UTC:", now_utc, ",", f"local time ({zoneinfo}):", now_local, file=stderr)

    dates = dates_to_download(zoneinfo, start_date_utc, None)
    for date_to_download in dates:
        print(torrent_link(date_to_download))
