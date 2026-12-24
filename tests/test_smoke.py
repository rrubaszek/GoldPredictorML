import socket
from datetime import datetime

import pandas as pd
import pytest
from pytest_socket import SocketBlockedError

from goldpredictorml import cli
from goldpredictorml.config import DataConfig


def test_cli_runs(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    # yfinance talks to the network through curl_cffi (libcurl), which pytest-socket
    # cannot block, so the update has to be replaced here.
    def fake_update(config: DataConfig, as_of: datetime) -> pd.DataFrame:
        assert as_of.tzinfo is not None
        return pd.DataFrame({"source": ["GC=F"]})

    monkeypatch.setattr(cli, "update", fake_update)
    cli.main()
    assert "Appended 1 rows" in capsys.readouterr().out


@pytest.mark.filterwarnings("ignore:A test tried to use socket:UserWarning")
def test_network_is_blocked() -> None:
    with pytest.raises(SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
