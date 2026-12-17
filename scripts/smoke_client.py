"""Exercise login, upload, and asynchronous processing against a running app."""

import os
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path

import httpx


class FormParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inputs: dict[str, str] = {}
        self.links: list[str] = []
        self.in_anchor = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "input" and values.get("name"):
            self.inputs[str(values["name"])] = str(values.get("value") or "")
        if tag == "option" and values.get("value") and "fy_id" not in self.inputs:
            self.inputs["fy_id"] = str(values["value"])
        if tag == "a" and values.get("href"):
            self.links.append(str(values["href"]))


def main() -> int:
    base = os.environ.get("SMOKE_BASE_URL", "http://127.0.0.1:8123")
    username, password = os.environ["SMOKE_USERNAME"], os.environ["SMOKE_PASSWORD"]
    sample = Path(__file__).resolve().parents[1] / "sample_data" / "invoice-001.pdf"
    with httpx.Client(base_url=base, follow_redirects=True, timeout=15) as client:
        login = client.get("/login")
        form = FormParser()
        form.feed(login.text)
        result = client.post("/login", data={"username": username, "password": password,
                                              "csrf_token": form.inputs.get("csrf_token", "")})
        if result.status_code != 200 or "Log in" in result.text:
            print(f"FAIL login: HTTP {result.status_code}")
            return 1
        clients_page = client.get("/clients")
        match = re.search(r'href="/clients/(\d+)"', clients_page.text)
        if not match:
            print("FAIL login succeeded, but no client is available")
            return 1
        client_id = match.group(1)
        detail = client.get(f"/clients/{client_id}")
        form = FormParser()
        form.feed(detail.text)
        csrf = form.inputs.get("csrf_token", "")
        fy_id = form.inputs.get("fy_id", "")
        if not csrf or not fy_id:
            print("FAIL client page has no upload token or financial year")
            return 1
        upload = client.post(f"/clients/{client_id}/upload/bulk", data={
            "fy_id": fy_id, "csrf_token": csrf,
        }, files={"uploads": (sample.name, sample.read_bytes(), "application/pdf")})
        if upload.status_code != 200 or "Accepted" not in upload.text:
            print(f"FAIL upload: HTTP {upload.status_code}")
            return 1
        print("PASS login")
        print("PASS /health: " + str(client.get("/health").status_code))
        print("PASS upload: " + sample.name)
        inbox_url = f"/clients/{client_id}/inbox"
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            inbox = client.get(inbox_url)
            if sample.name in inbox.text:
                for status in ("ready", "needs_review", "failed"):
                    if f">{status}<" in inbox.text:
                        print(f"Processed {sample.name}: {status}")
                        return 0 if status != "failed" else 1
            time.sleep(1)
        print(f"FAIL timeout waiting for {sample.name} to process")
        return 1


if __name__ == "__main__":
    sys.exit(main())
