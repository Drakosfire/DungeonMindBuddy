from concurrent.futures import ThreadPoolExecutor
import shutil
import ssl

import pytest

from apps.live_control_server.services import plan_jev_writer as writer


@pytest.fixture
def transports(monkeypatch):
    for name in ("SSL_CERT_DIR", "SSL_CERT_FILE", "SSLKEYLOGFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(writer.httpx, "AsyncHTTPTransport", lambda **options: options)
    return writer._writer_transport


def test_writer_transport_reuses_only_thread_local_verified_context(transports, tmp_path, monkeypatch):
    bundle = tmp_path / "roots.pem"
    shutil.copyfile(writer.certifi.where(), bundle)
    monkeypatch.setattr(writer.certifi, "where", lambda: str(bundle))
    first = transports()
    second = transports()
    assert first is not second and first["retries"] == 0
    context = first["verify"]
    assert context is second["verify"]
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    with ThreadPoolExecutor(1) as worker:
        assert worker.submit(transports).result()["verify"] is not context
    bundle.write_bytes(bundle.read_bytes() + b"\n")
    assert transports()["verify"] is not context
    bundle.write_bytes(b"invalid")
    with pytest.raises(ssl.SSLError):
        transports()


@pytest.mark.parametrize("name", ["SSL_CERT_DIR", "SSL_CERT_FILE", "SSLKEYLOGFILE"])
def test_writer_transport_leaves_explicit_settings_to_httpx(transports, monkeypatch, name):
    transports()
    monkeypatch.setenv(name, "custom")
    assert transports() == {"retries": 0}
