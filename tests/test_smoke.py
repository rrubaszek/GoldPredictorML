import socket

import pandas as pd
import pytest
from pytest_socket import SocketBlockedError

from goldpredictorml import main as main_module
from goldpredictorml.config import DataConfig


def test_main_runs(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    # yfinance talks to the network through curl_cffi (libcurl), which pytest-socket
    # cannot block, so the download has to be replaced here.
    def fake_run(config: DataConfig) -> pd.DataFrame:
        return pd.DataFrame({"GC=F": [2000.0]})

    monkeypatch.setattr(main_module, "run", fake_run)
    main_module.main()
    assert "GC=F" in capsys.readouterr().out


@pytest.mark.filterwarnings("ignore:A test tried to use socket:UserWarning")
def test_network_is_blocked() -> None:
    with pytest.raises(SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
