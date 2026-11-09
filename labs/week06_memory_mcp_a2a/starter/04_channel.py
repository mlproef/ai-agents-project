"""Own A2A-style channel, built from the three marked pieces in 03_a2a.py.

    python 04_channel.py

Standard library only. No key, no model, no network beyond localhost.
A2A-style, not a certified implementation: the agent card, the task
lifecycle, and the artifact. The demonstration file is left as given.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8972

# The card. The client fetches this and decides from declared skills.
CARD = {
    "name": "hours-agent",
    "description": "Looks up opening hours for a Remerbaach desk.",
    "url": f"http://127.0.0.1:{PORT}",
    "version": "1.0",
    "skills": [{
        "id": "hours",
        "name": "Look up opening hours",
        "description": "Returns the weekday hours of one municipal desk.",
        "inputModes": ["text/plain"],
        "outputModes": ["text/plain"],
    }],
}

HOURS = {
    "Bierger-Center": "Monday to Friday, 08:00 to 17:00",
    "waste collection": "Tuesday, 07:00 to 12:00",
}

LOCAL_HOURS = "Monday to Friday, 09:00 to 16:00"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/.well-known/agent.json":
            self._send(200, CARD)
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        request = json.loads(self.rfile.read(length) or b"{}")
        text = request.get("message", {}).get("parts", [{}])[0].get("text", "")
        task_id = request.get("taskId", "task-1")

        # The task lifecycle. The reply is a terminal state, not a bare value.
        if "FAIL" in text:
            self._send(200, {
                "taskId": task_id,
                "state": "failed",
                "error": "no desk by that name",
            })
            return
        if "SLOW" in text:
            time.sleep(5)
            self._send(200, {
                "taskId": task_id,
                "state": "completed",
                "artifact": {"parts": [{"text": "too late"}]},
            })
            return
        if "EMPTY" in text:
            self._send(200, {
                "taskId": task_id,
                "state": "completed",
                "artifact": {"parts": [{"data": {"desk": "unknown"}}]},
            })
            return

        hours = HOURS.get(text.strip())
        if hours is None:
            self._send(200, {
                "taskId": task_id,
                "state": "failed",
                "error": "no desk by that name",
            })
            return
        self._send(200, {
            "taskId": task_id,
            "state": "completed",
            "artifact": {"parts": [{"text": hours}]},
        })

    def _send(self, code: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve():
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


def fetch_card() -> dict:
    with urllib.request.urlopen(
            f"http://127.0.0.1:{PORT}/.well-known/agent.json", timeout=5) as r:
        return json.loads(r.read())


def delegate(text: str, task_id: str, timeout: float = 3.0) -> dict:
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/",
        data=json.dumps({
            "taskId": task_id,
            "message": {"parts": [{"text": text}]},
        }).encode(),
        headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as r:
        return json.loads(r.read())


def main() -> int:
    server = mp.Process(target=serve, daemon=True)
    server.start()
    time.sleep(1.5)

    try:
        card = fetch_card()
        skills = [s["id"] for s in card["skills"]]
        print(f"card fetched: {card['name']}, skills {skills}\n")

        print("1 delegated")
        print(f"   -> {delegate('Bierger-Center', 'task-1')}")

        print("\n2 not delegated")
        if "translate" not in skills:
            print("   -> the card declares no 'translate' skill, so this is "
                  "handled locally and no request is sent")

        print("\n3 failed")
        result = delegate("FAIL please", "task-3")
        print(f"   -> {result}")
        print(f"   policy here: fall back to '{LOCAL_HOURS}' and mark the "
              "answer degraded. Escalating to a human is equally defensible.")

        print("\n4 timed out")
        try:
            delegate("SLOW please", "task-4", timeout=2.0)
        except (urllib.error.URLError, TimeoutError) as exc:
            print(f"   -> timeout after 2.0s ({type(exc).__name__})")
            print("   the task id 'task-4' is kept, because the work may "
                  "still be running and an abandoned id cannot be chased")

        print("\n5 an artifact whose parts are not text")
        result = delegate("EMPTY please", "task-5")
        parts = result["artifact"]["parts"]
        if not any("text" in p for p in parts):
            print(f"   -> artifact has no text part: {parts}")
            print("   report the mismatch rather than stringifying it.")
    finally:
        server.terminate()
    return 0


if __name__ == "__main__":
    mp.set_start_method("spawn")
    raise SystemExit(main())
