"""In-memory mock of the Verda public API (the subset verda_run.py uses), for offline tests.

Instances go provisioning -> running (ip 127.0.0.1) after a few GETs; a delete makes them `deleting`, then 404.
A pre-existing instance `llm-box` (not ours) must never be touched. Every request is recorded in `calls`.
"""
import json
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CLIENT_ID, CLIENT_SECRET = "mock-client-id-123", "mock-client-secret-456"
TOKEN = "eyJmockheader12.mockpayload.mocksig"


def itype(name, n, price, locs):
    return {"instance_type": name, "gpu": {"number_of_gpus": n, "description": "%dx" % n},
            "gpu_memory": {"size_in_gigabytes": 48 * n}, "cpu": {"number_of_cores": 10 * n},
            "memory": {"size_in_gigabytes": 60 * n}, "name": "RTX 6000 Ada 48GB", "model": "RTX 6000 Ada",
            "price_per_hour": str(price), "spot_price": str(price / 2), "currency": "usd",
            "location_prices": [{"location_code": l, "price_per_hour": str(price), "spot_price": str(price / 2)}
                                for l in locs]}


class State:
    def __init__(self, price=1.62, no_capacity=(), boot_polls=2):
        self.lock = threading.Lock()
        self.calls = []
        self.price = price
        self.no_capacity = set(no_capacity)
        self.boot_polls = boot_polls
        self.keys = []
        self.instances = {"other-1": {"id": "other-1", "hostname": "llm-box", "status": "running", "ip": "10.9.9.9",
                                      "instance_type": "1A100.22V", "location": "FIN-01", "price_per_hour": 2.4,
                                      "volume_ids": ["other-vol"], "os_volume_id": "other-vol", "tags": [],
                                      "description": "model lane", "created_at": "2026-11-28T10:00:00Z"}}
        self.volumes = {"other-vol": {"id": "other-vol", "name": "llm-box-os", "status": "attached", "size": 100,
                                      "instance_id": "other-1"}}
        self.trash = {}
        self.polls = {}
        self.deploys = []
        self.deletes = []


class Handler(BaseHTTPRequestHandler):
    state = None

    def log_message(self, *a):
        pass

    def _send(self, code, obj=None):
        body = b"" if obj is None else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"null") if n else None

    def _authed(self):
        return self.headers.get("Authorization") == "Bearer " + TOKEN

    def handle_any(self, method):
        st = self.state
        u = urlparse(self.path)
        path, q = u.path, parse_qs(u.query)
        body = self._body() if method in ("POST", "PUT", "DELETE") else None
        with st.lock:
            st.calls.append((method, path, body))
        if path == "/v1/oauth2/token" and method == "POST":
            if body.get("client_id") == CLIENT_ID and body.get("client_secret") == CLIENT_SECRET:
                return self._send(200, {"access_token": TOKEN, "token_type": "Bearer", "expires_in": 3600,
                                        "refresh_token": "mock-refresh-token-789", "scope": "cloud-api-v1"})
            return self._send(401, {"code": "unauthorized_request", "message": "Invalid client id or client secret"})
        if path == "/v1/instance-types":
            return self._send(200, [itype("1RTX6000ADA.10V", 1, st.price, ["FIN-01", "FIN-02"]),
                                    itype("2RTX6000ADA.20V", 2, st.price * 2, ["FIN-01", "FIN-02"])])
        if not self._authed():
            return self._send(401, {"code": "unauthorized_request", "message": "Access token is missing or invalid"})
        with st.lock:
            return self.route(method, path, q, body)

    def route(self, method, path, q, body):
        st = self.state
        if path == "/v1/balance":
            return self._send(200, {"amount": 100.0, "currency": "eur"})
        if path == "/v1/locations":
            return self._send(200, [{"code": "FIN-01", "name": "Finland 1", "country_code": "FI"},
                                    {"code": "FIN-02", "name": "Finland 2", "country_code": "FI"}])
        if path == "/v1/instance-availability":
            return self._send(200, [{"location_code": l, "availabilities": ["1RTX6000ADA.10V", "2RTX6000ADA.20V"]}
                                    for l in ("FIN-01", "FIN-02")])
        if path == "/v1/images":
            return self._send(200, [{"id": "img", "image_type": "24.04.cuda13.4", "name": "Ubuntu 24.04 + CUDA 13.4",
                                     "is_default": False, "details": [], "category": "ubuntu", "is_cluster": False}])
        if path == "/v1/ssh-keys":
            if method == "GET":
                return self._send(200, st.keys)
            k = {"id": str(uuid.uuid4()), "name": body["name"], "key": body["key"], "fingerprint": None}
            st.keys.append(k)
            return self._send(201, k["id"])
        if path == "/v1/instances" and method == "GET":
            return self._send(200, [self.view(i) for i in st.instances.values()])
        if path == "/v1/instances" and method == "POST":
            for f in ("instance_type", "image", "hostname", "location_code", "ssh_key_ids"):
                if not body.get(f):
                    return self._send(400, {"code": "invalid_request", "message": "missing " + f})
            if body["location_code"] in st.no_capacity:
                return self._send(503, {"code": "service_unavailable", "message": "No capacity available"})
            iid = str(uuid.uuid4())
            vid = str(uuid.uuid4())
            st.volumes[vid] = {"id": vid, "name": body["os_volume"]["name"], "status": "attached",
                               "size": body["os_volume"]["size"], "instance_id": iid}
            st.instances[iid] = {"id": iid, "hostname": body["hostname"], "status": "provisioning", "ip": None,
                                 "instance_type": body["instance_type"], "location": body["location_code"],
                                 "price_per_hour": st.price, "volume_ids": [vid], "os_volume_id": vid,
                                 "tags": [dict(t, id="t") for t in body.get("tags", [])],
                                 "description": body.get("description", ""), "created_at": "now"}
            st.deploys.append(body)
            return self._send(202, iid)
        m = re.fullmatch(r"/v1/instances/([^/]+)", path)
        if m and method == "GET":
            i = st.instances.get(m.group(1))
            if not i:
                return self._send(404, {"code": "not_found", "message": "Instance not found"})
            st.polls[i["id"]] = st.polls.get(i["id"], 0) + 1
            if i["status"] == "provisioning" and st.polls[i["id"]] > st.boot_polls:
                i["status"], i["ip"] = "running", "127.0.0.1"
            elif i["status"] == "deleting":
                st.instances.pop(i["id"])
                return self._send(404, {"code": "not_found", "message": "Instance not found"})
            return self._send(200, self.view(i))
        if path == "/v1/instances" and method == "PUT":
            ids = body["id"] if isinstance(body["id"], list) else [body["id"]]
            res = []
            for iid in ids:
                i = st.instances.get(iid)
                if not i:
                    res.append({"instanceId": iid, "action": body["action"], "status": "error", "error": "not found",
                                "statusCode": 404})
                    continue
                if body["action"] == "delete":
                    if i["id"] == "other-1":
                        raise AssertionError("the runner tried to delete a non-summit instance")
                    st.deletes.append(body)
                    i["status"] = "deleting"
                    for vid in body.get("volume_ids") or [i["os_volume_id"]]:
                        v = st.volumes.pop(vid, None)
                        if v and not body.get("delete_permanently"):
                            st.trash[vid] = dict(v, status="deleted", is_permanently_deleted=False)
                res.append({"instanceId": iid, "action": body["action"], "status": "success"})
            return self._send(202, res)
        if path == "/v1/volumes" and method == "GET":
            return self._send(200, list(st.volumes.values()))
        if path == "/v1/volumes/trash":
            return self._send(200, list(st.trash.values()))
        if path == "/v1/volumes" and method == "PUT":
            v = st.volumes.pop(body["id"], None)
            if v and v["id"] == "other-vol":
                raise AssertionError("the runner tried to delete a non-summit volume")
            return self._send(202)
        m = re.fullmatch(r"/v1/volumes/([^/]+)", path)
        if m and method == "DELETE":
            st.trash.pop(m.group(1), None)
            return self._send(204)
        return self._send(404, {"code": "not_found", "message": "no mock for %s %s" % (method, path)})

    @staticmethod
    def view(i):
        return dict(i)

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def do_PUT(self):
        self.handle_any("PUT")

    def do_DELETE(self):
        self.handle_any("DELETE")


def serve(state):
    handler = type("H", (Handler,), {"state": state})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
