"""Minimal Chrome DevTools Protocol driver (stdlib + websocket-client).

Used to drive the H5 build in a real Chromium under mobile emulation,
so we can prove what the payment flow actually does on a phone.
"""
import json
import time
import urllib.request

import websocket


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self._id = 0
        self.events = []

    def send(self, method, params=None, timeout=30):
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.ws.settimeout(max(0.5, deadline - time.time()))
            try:
                raw = self.ws.recv()
            except Exception:
                continue
            msg = json.loads(raw)
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            if "method" in msg:
                self.events.append(msg)
        raise TimeoutError(f"{method} timed out after {timeout}s")

    def eval(self, expr, await_promise=False, timeout=30):
        r = self.send(
            "Runtime.evaluate",
            {
                "expression": expr,
                "returnByValue": True,
                "awaitPromise": await_promise,
                "userGesture": True,
            },
            timeout=timeout,
        )
        if r.get("exceptionDetails"):
            exc = r["exceptionDetails"]
            text = (exc.get("exception") or {}).get("description") or exc.get("text")
            return {"__error__": text}
        return r.get("result", {}).get("value")

    def drain_events(self, seconds=1.0):
        end = time.time() + seconds
        self.ws.settimeout(0.3)
        while time.time() < end:
            try:
                msg = json.loads(self.ws.recv())
            except Exception:
                continue
            if "method" in msg:
                self.events.append(msg)

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def new_tab(url="about:blank", port=9222):
    """Create a fresh tab and return its websocket debugger url."""
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?{urllib.parse.quote(url, safe='')}",
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def list_tabs(port=9222):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10) as resp:
        return json.loads(resp.read())


import urllib.parse  # noqa: E402  (kept near use for clarity)
