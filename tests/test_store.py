from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from goldpredictorml.config import Market
from goldpredictorml.data import store

FIRST_RUN = datetime(2025, 1, 10, 6, 0, tzinfo=UTC)
LATER_RUN = datetime(2025, 3, 1, 6, 0, tzinfo=UTC)

NEW_YORK_17 = Market(timezone="America/New_York", close=timedelta(hours=17))
LONDON_EOD = Market(timezone="Europe/London", close=timedelta(hours=24))


def fresh(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """A download: (date, source, close), other values fixed, published at 22:00 UTC."""
    df = pd.DataFrame(rows, columns=["date", "source", "close"])
    df["date"] = pd.to_datetime(df["date"])
    for column in store.VALUE_COLUMNS:
        if column != "close":
            df[column] = 1.0
    df["published_at"] = (df["date"] + pd.Timedelta(hours=22)).dt.tz_localize("UTC")
    return df


def close_of(df: pd.DataFrame, day: str, source: str) -> float:
    return float(df.loc[(df["date"] == day) & (df["source"] == source), "close"].item())


# --- publication_times ---------------------------------------------------------------------


def test_publication_times_follow_each_market_and_dst() -> None:
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-01-02", "2025-07-02", "2025-01-02"]),
            "source": ["GC=F", "GC=F", "EURUSD=X"],
        }
    )
    published = store.publication_times(df, {"GC=F": NEW_YORK_17, "EURUSD=X": LONDON_EOD})
    assert list(published) == [
        pd.Timestamp("2025-01-02 22:00", tz="UTC"),  # 17:00 EST
        pd.Timestamp("2025-07-02 21:00", tz="UTC"),  # 17:00 EDT
        pd.Timestamp("2025-01-03 00:00", tz="UTC"),  # London midnight, winter
    ]


# --- versions_to_append --------------------------------------------------------------------


def test_first_download_gets_publication_times() -> None:
    download = fresh([("2025-01-02", "GC=F", 2000.0), ("2025-01-03", "GC=F", 2010.0)])
    added = store.versions_to_append(store.empty(), download, FIRST_RUN)

    assert list(added.columns) == store.COLUMNS
    assert list(added["known_at"]) == list(download["published_at"])


def test_unchanged_download_appends_nothing() -> None:
    stored = store.versions_to_append(
        store.empty(), fresh([("2025-01-02", "GC=F", 2000.0)]), FIRST_RUN
    )
    again = fresh([("2025-01-02", "GC=F", 2000.0 * (1 + 3e-7))])  # float32 noise
    assert store.versions_to_append(stored, again, LATER_RUN).empty


def test_correction_and_new_day_get_download_time() -> None:
    stored = store.versions_to_append(
        store.empty(), fresh([("2025-01-02", "GC=F", 2000.0)]), FIRST_RUN
    )
    download = fresh([("2025-01-02", "GC=F", 2005.0), ("2025-01-03", "GC=F", 2010.0)])

    added = store.versions_to_append(stored, download, LATER_RUN)

    assert list(added["close"]) == [2005.0, 2010.0]
    assert (added["known_at"] == pd.Timestamp(LATER_RUN)).all()


def test_new_ticker_history_gets_publication_times() -> None:
    stored = store.versions_to_append(
        store.empty(), fresh([("2025-01-02", "GC=F", 2000.0)]), FIRST_RUN
    )
    download = fresh([("2025-01-02", "GC=F", 2000.0), ("2025-01-02", "SI=F", 30.0)])

    added = store.versions_to_append(stored, download, LATER_RUN)

    assert list(added["source"]) == ["SI=F"]
    assert list(added["known_at"]) == [pd.Timestamp("2025-01-02 22:00", tz="UTC")]


# --- read_as_of, save, load ----------------------------------------------------------------


@pytest.fixture
def corrected_store(tmp_path: Path) -> Path:
    """GC=F on 2025-01-02 published as 2000, corrected to 2005 at LATER_RUN."""
    path = tmp_path / "raw.csv"
    store.append(
        path,
        store.versions_to_append(store.empty(), fresh([("2025-01-02", "GC=F", 2000.0)]), FIRST_RUN),
    )
    store.append(
        path,
        store.versions_to_append(
            store.load(path), fresh([("2025-01-02", "GC=F", 2005.0)]), LATER_RUN
        ),
    )
    return path


def test_read_as_of_sees_each_version_at_its_time(corrected_store: Path) -> None:
    before_publication = datetime(2025, 1, 2, 21, 59, tzinfo=UTC)
    assert store.read_as_of(corrected_store, before_publication).empty

    old = store.read_as_of(corrected_store, LATER_RUN - timedelta(seconds=1))
    new = store.read_as_of(corrected_store, LATER_RUN)
    assert close_of(old, "2025-01-02", "GC=F") == 2000.0
    assert close_of(new, "2025-01-02", "GC=F") == 2005.0


def test_old_versions_are_kept_on_disk(corrected_store: Path) -> None:
    lines = corrected_store.read_text().splitlines()
    assert lines[0] == ",".join(store.COLUMNS)
    assert lines[1].startswith("2025-01-02,GC=F,2025-01-02T22:00:00Z,")
    assert lines[2].startswith("2025-01-02,GC=F,2025-03-01T06:00:00Z,")


def test_save_load_round_trip(tmp_path: Path) -> None:
    versions = store.versions_to_append(
        store.empty(),
        fresh([("2025-01-02", "GC=F", 2000.123456789), ("2025-01-02", "TLT", 87.0)]),
        FIRST_RUN,
    )
    path = tmp_path / "nested" / "raw.csv"
    store.save(versions, path)

    assert not path.with_name(path.name + ".tmp").exists()
    pd.testing.assert_frame_equal(store.load(path), versions, check_dtype=False)


def test_naive_as_of_is_refused() -> None:
    with pytest.raises(ValueError, match="timezone"):
        store.to_utc(datetime(2025, 1, 1))  # noqa: DTZ001
