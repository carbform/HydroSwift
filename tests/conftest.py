import pytest

from hydroswift.sources.nwdp import NwdpClient


@pytest.fixture(autouse=True)
def no_retry_pauses(monkeypatch):
    monkeypatch.setattr(NwdpClient, "retry_wait", 0)
