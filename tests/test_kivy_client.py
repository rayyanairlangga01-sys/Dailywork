import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from kivy_companion.client import APIError, DailyworkClient, normalize_server_url


def test_normalize_server_url_accepts_origin_and_rejects_paths_or_credentials():
    assert normalize_server_url(" https://dailywork.example/ ") == "https://dailywork.example"
    assert normalize_server_url("http://192.168.1.20:8000") == "http://192.168.1.20:8000"
    for invalid in ("", "ftp://server", "https://user:pass@server", "https://server/api", "https://server?q=1", "https://server:invalid"):
        with pytest.raises(ValueError):
            normalize_server_url(invalid)


def test_login_keeps_cookie_session_and_loads_profile_and_tasks():
    requests_seen = []

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body, cookie=False):
            encoded = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            if cookie:
                self.send_header("Set-Cookie", "dw_session=test-session; Path=/; HttpOnly; SameSite=Lax")
            self.end_headers()
            self.wfile.write(encoded)

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))\n            body = json.loads(raw) if raw else None
            requests_seen.append((self.command, self.path, body, self.headers.get("Cookie"), self.headers.get("Origin")))
            if self.path == "/api/auth/login":
                self._send(200, {"user": {"id": 7}}, cookie=True)
            elif self.path == "/api/auth/logout":
                self._send(200, {"ok": True})
            else:
                self._send(404, {"detail": "not found"})

        def do_GET(self):
            requests_seen.append((self.command, self.path, None, self.headers.get("Cookie"), self.headers.get("Origin")))
            if self.path == "/api/auth/me":
                self._send(200, {"id": 7, "name": "Student"})
            elif self.path == "/api/tasks":
                self._send(200, [{"id": 1, "title": "Study", "status": "pending"}])
            else:
                self._send(404, {"detail": "not found"})

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    client = DailyworkClient(base_url)
    try:
        profile, tasks = client.login("student@example.test", "secret")
        assert profile["name"] == "Student"
        assert tasks[0]["title"] == "Study"
        assert requests_seen[0][0:3] == ("POST", "/api/auth/login", {"email": "student@example.test", "password": "secret"})
        assert requests_seen[0][4] == base_url
        assert requests_seen[1][3] == "dw_session=test-session"
        assert requests_seen[2][3] == "dw_session=test-session"
        client.logout()
        assert requests_seen[3][3] == "dw_session=test-session"
        assert not client.session.cookies
    finally:
        client.session.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_client_uses_server_error_detail():
    class FakeResponse:
        ok = False
        status_code = 401

        def json(self):
            return {"detail": "Email or password incorrect"}

    client = DailyworkClient("http://127.0.0.1:8000")
    client.session.request = lambda *args, **kwargs: FakeResponse()
    with pytest.raises(APIError, match="Email or password incorrect"):
        client._request("POST", "auth/login", {})
    client.session.close()


def test_client_reports_network_failure_without_leaking_request_details():
    import requests

    client = DailyworkClient("http://127.0.0.1:8000")
    client.session.request = lambda *args, **kwargs: (_ for _ in ()).throw(requests.ConnectionError("secret connection detail"))
    with pytest.raises(APIError, match="Could not connect"):
        client.get_tasks()
    client.session.close()
