"""Exercise real Nginx and systemd-socket-proxyd with a disposable HTTP writer."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time
from urllib.request import urlopen, Request
from urllib.error import HTTPError

ROOT = Path(__file__).parent
writes = []
ready = threading.Event()


class Writer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if ready.is_set() else 503)
        self.end_headers()
        self.wfile.write(b"ready")

    def do_POST(self):
        data = self.rfile.read(int(self.headers["Content-Length"]))
        writes.append(data)
        if data == b"lost":
            self.close_connection = True
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def main():
    with closing(socket.socket()) as a, closing(socket.socket()) as b, closing(socket.socket()) as c:
        for sock in (a, b, c):
            sock.bind(("127.0.0.1", 0))
        primary, backup, edge = [s.getsockname()[1] for s in (a, b, c)]

    def config(name):
        return (ROOT / name).read_text().replace("127.0.0.1:8080", f"127.0.0.1:{primary}").replace(
            "127.0.0.1:18080", f"127.0.0.1:{backup}")

    def fetch(data=None, path="/health/ready"):
        with urlopen(Request(f"http://127.0.0.1:{edge}{path}", data=data), timeout=12) as response:
            return response.read()

    unit = dict(line.split("=", 1) for line in config("buddy-cutover.service").splitlines() if "=" in line)
    with tempfile.TemporaryDirectory() as temp:
        conf = Path(temp) / "nginx.conf"
        conf.write_text("events {} http { access_log off; " + config("buddy-upstream.conf")
                        + f"server {{ listen 127.0.0.1:{edge}; " + config("nginx-buddy.conf") + "}}")
        container = subprocess.check_output([
            "docker", "run", "--rm", "-d", "--network=host", "-v", f"{conf}:/etc/nginx/nginx.conf:ro",
            "nginx:stable-alpine"], text=True).strip()
        try:
            with ThreadingHTTPServer(("127.0.0.1", primary), Writer) as old:
                ready.set()
                threading.Thread(target=old.serve_forever, daemon=True).start()
                for _ in range(50):
                    try:
                        assert fetch() == b"ready"
                        break
                    except OSError:
                        time.sleep(.1)
                else:
                    raise AssertionError("Nginx startup failed")
                old.shutdown()
                ready.clear()

            relay = subprocess.Popen(["systemd-socket-activate", "-l", f"127.0.0.1:{backup}",
                                      "/bin/sh", "-ec", unit["ExecStartPre"] + " && exec " + unit["ExecStart"]])
            try:
                time.sleep(.2)
                with ThreadPoolExecutor(4) as pool:
                    read = pool.submit(fetch)
                    write = pool.submit(fetch, b"once")
                    asset = pool.submit(fetch, None, "/assets/check.js")
                    time.sleep(.4)
                    with ThreadingHTTPServer(("127.0.0.1", primary), Writer) as new:
                        threading.Thread(target=new.serve_forever, daemon=True).start()
                        time.sleep(.8)
                        assert not writes and not read.done()
                        ready.set()
                        assert read.result() == asset.result() == b"ready"
                        assert write.result() == b"once" and writes == [b"once"]
                        time.sleep(2.2)
                        assert fetch() == b"ready"
                        try:
                            fetch(b"lost")
                        except HTTPError as error:
                            assert error.code == 502
                        else:
                            raise AssertionError("ambiguous write must fail")
                        assert writes == [b"once", b"lost"]
                        new.shutdown()
            finally:
                relay.terminate()
                relay.wait(timeout=5)
        finally:
            subprocess.run(["docker", "stop", container], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
