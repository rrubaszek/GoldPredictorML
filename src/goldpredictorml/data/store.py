"""Append-only price store with known_at (ADR-001).

Every row is one version of the values for a (date, source) pair. Rows are never
changed: a new version is appended when a pair is new or its newest values differ.
Reading for a moment T takes, for each pair, the newest version known at T.
"""

from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from goldpredictorml.config import Market

KEY = ["date", "source"]
# Unadjusted prices and corporate actions: adjusted prices are recomputed relative to
# today, so every dividend would add a new version of the whole history.
VALUE_COLUMNS = ["open", "high", "low", "close", "volume", "dividends", "stock_splits"]
COLUMNS = [*KEY, "known_at", *VALUE_COLUMNS]
REVISION_RTOL = 1e-6  # Yahoo serves float32: smaller differences are noise, not revisions

DATE_FORMAT = "%Y-%m-%d"
KNOWN_AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def to_utc(moment: datetime) -> pd.Timestamp:
    """known_at precision is one second; naive datetimes are refused."""
    if moment.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    return pd.Timestamp(moment).tz_convert("UTC").floor("s")


def publication_times(fresh: pd.DataFrame, markets: Mapping[str, Market]) -> pd.Series:
    """When each bar became final: its date plus its market's closing time, in UTC."""
    parts = []
    for source, group in fresh.groupby("source", sort=False):
        market = markets[str(source)]
        local = (group["date"] + market.close).dt.tz_localize(market.timezone)
        parts.append(local.dt.tz_convert("UTC"))
    if not parts:
        return pd.Series(pd.NaT, index=fresh.index, dtype="datetime64[ns, UTC]")
    return pd.concat(parts).reindex(fresh.index)


def latest(versions: pd.DataFrame, as_of: datetime | None = None) -> pd.DataFrame:
    """For each (date, source), the newest version known at as_of (all versions if None)."""
    if as_of is not None:
        versions = versions[versions["known_at"] <= to_utc(as_of)]
    newest = versions.sort_values("known_at", kind="stable").drop_duplicates(KEY, keep="last")
    return newest.sort_values(KEY).reset_index(drop=True)


def versions_to_append(stored: pd.DataFrame, fresh: pd.DataFrame, as_of: datetime) -> pd.DataFrame:
    """Rows to append for a download made at as_of.

    fresh has KEY, published_at and VALUE_COLUMNS. A row is appended when its pair is
    missing from the store or its newest stored values differ. known_at is the
    download time, except for the first download of a source: that history gets its
    publication time, assuming it was never corrected afterwards.
    """
    current = latest(stored).set_index(KEY)
    incoming = fresh.set_index(KEY)

    is_new = ~incoming.index.isin(current.index)
    common = incoming.index[~is_new]
    same = np.isclose(
        current.loc[common, VALUE_COLUMNS].to_numpy(dtype=float),
        incoming.loc[common, VALUE_COLUMNS].to_numpy(dtype=float),
        rtol=REVISION_RTOL,
        equal_nan=True,
    ).all(axis=1)
    is_changed = incoming.index.isin(common[~same])

    added = incoming[is_new | is_changed].reset_index()
    first_download = ~added["source"].isin(set(stored["source"]))
    added["known_at"] = added["published_at"].where(first_download, to_utc(as_of))
    return added[COLUMNS]


def empty() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.Series(dtype="datetime64[ns]"),
            "source": pd.Series(dtype=str),
            "known_at": pd.Series(dtype="datetime64[ns, UTC]"),
            **{column: pd.Series(dtype=float) for column in VALUE_COLUMNS},
        }
    )


def load(path: Path) -> pd.DataFrame:
    """All versions; an empty store when the file does not exist yet."""
    if not path.exists():
        return empty()
    df = pd.read_csv(path, dtype={"source": str})
    df["date"] = pd.to_datetime(df["date"], format=DATE_FORMAT)
    df["known_at"] = pd.to_datetime(df["known_at"], format=KNOWN_AT_FORMAT, utc=True)
    return df[COLUMNS]


def save(versions: pd.DataFrame, path: Path) -> None:
    """Write the CSV atomically: an interrupted run never leaves a truncated file behind."""
    out = versions.sort_values([*KEY, "known_at"]).copy()
    out["date"] = out["date"].dt.strftime(DATE_FORMAT)
    out["known_at"] = out["known_at"].dt.strftime(KNOWN_AT_FORMAT)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    out[COLUMNS].to_csv(tmp, index=False)
    tmp.replace(path)


def append(path: Path, added: pd.DataFrame) -> None:
    if added.empty:
        return
    stored = load(path)
    save(added if stored.empty else pd.concat([stored, added], ignore_index=True), path)


def read_as_of(path: Path, as_of: datetime) -> pd.DataFrame:
    """The data as it was known at as_of: one row per (date, source)."""
    return latest(load(path), as_of)
