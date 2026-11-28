"""Small authenticated API client for the optional Kivy companion."""
from urllib.parse import urlsplit

import requests


class APIError(RuntimeError):
    pass


def normalize_server_url(value: str) -> str:
    value = value.strip().rstrip("/")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Enter a server origin such as https://dailywork.example or http://192.168.1.10:8000")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("Server URL has an invalid port") from exc
    return value


class DailyworkClient:
    def __init__(self, server_url: str):
        self.server_url = normalize_server_url(server_url)
        self.session = requests.Session()

    def _request(self, method: str, path: str, payload=None):
        try:
            response = self.session.request(
                method,
                f"{self.server_url}/api/{path.lstrip('/')}",
                json=payload,
                headers={"Origin": self.server_url} if method.upper() not in {"GET", "HEAD"} else None,
                timeout=15,
            )
        except requests.RequestException as exc:
            raise APIError("Could not connect to Dailywork server. Check the URL and network.") from exc
        try:
            data = response.json()
        except ValueError:
            data = {}
        if not response.ok:
            detail = data.get("detail") if isinstance(data, dict) else None
            raise APIError(detail if isinstance(detail, str) else f"Server returned HTTP {response.status_code}")
        return data

    def login(self, email: str, password: str):
        data = self._request("POST", "auth/login", {"email": email, "password": password})
        if not isinstance(data, dict) or not isinstance(data.get("user"), dict):
            raise APIError("Login response was invalid.")
        profile = self._request("GET", "auth/me")
        tasks = self.get_tasks()
        return profile, tasks

    def get_tasks(self):
        data = self._request("GET", "tasks")
        if not isinstance(data, list):
            raise APIError("Task response was invalid.")
        return data

    def logout(self):
        try:
            self._request("POST", "auth/logout")
        finally:
            self.session.cookies.clear()
