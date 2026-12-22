import socket

import pytest
from pytest_socket import SocketBlockedError

from goldpredictorml.main import main


def test_main_runs(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    assert "goldpredictorml" in capsys.readouterr().out


@pytest.mark.filterwarnings("ignore:A test tried to use socket:UserWarning")
def test_network_is_blocked() -> None:
    with pytest.raises(SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
