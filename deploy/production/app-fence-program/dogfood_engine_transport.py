"""Exact service replacement from a sealed Docker inspect snapshot; no Compose inference."""

import copy, http.client, socket, json


class UnixHTTP(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect("/var/run/docker.sock")


def request(method, path, value=None):
    c = UnixHTTP("localhost", timeout=60)
    data = None if value is None else json.dumps(value).encode()
    c.request(method, path, body=data, headers={"Content-Type": "application/json"})
    r = c.getresponse()
    body = r.read()
    c.close()
    if r.status >= 300:
        raise RuntimeError(
            "Docker Engine " + method + " failed status=" + str(r.status)
        )
    return json.loads(body) if body else None


def payload(old, image, meta):
    config = copy.deepcopy(old["Config"])
    config["Image"] = image
    config["Labels"].update(meta["Config"].get("Labels") or {})
    host = copy.deepcopy(old["HostConfig"])
    assert not host.get("AutoRemove")
    assert host["NetworkMode"] == "dmb-worldgraph-private-loopback"
    endpoints = {}
    for name, value in old["NetworkSettings"]["Networks"].items():
        assert (
            not value.get("IPAMConfig")
            and not value.get("Links")
            and not value.get("DriverOpts")
        )
        aliases = [
            x
            for x in (value.get("Aliases") or [])
            if x not in (old["Id"], old["Id"][:12])
        ]
        endpoints[name] = {
            "Aliases": aliases,
            "GwPriority": value.get("GwPriority", 0),
            "NetworkID": value["NetworkID"],
        }
    return dict(
        config, HostConfig=host, NetworkingConfig={"EndpointsConfig": endpoints}
    )


def canonical_host(value):
    result = copy.deepcopy(value)
    if result.get("OomKillDisable") is None:
        result["OomKillDisable"] = False
    return result
