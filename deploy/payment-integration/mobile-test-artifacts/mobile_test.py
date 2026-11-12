"""Mobile-emulation smoke test for the short-drama H5 (recharge/payment flow).

Runs against the local dev frontend (5173) in a real Chromium driven over CDP,
with an iPhone user agent + mobile viewport. Reports what a phone actually sees.
"""
import json
import sys
import time

from cdp import CDP, list_tabs

BASE = "http://127.0.0.1:5173"
OUT = {}

tabs = [t for t in list_tabs() if t.get("type") == "page"]
if not tabs:
    print("NO PAGE TAB")
    sys.exit(1)
tab = tabs[0]
print(f"tab: {tab.get('url')}")

c = CDP(tab["webSocketDebuggerUrl"])

c.send("Page.enable")
c.send("Runtime.enable")
c.send("Log.enable")
c.send("Network.enable")

# --- Real mobile emulation (device metrics + touch) -------------------------
c.send(
    "Emulation.setDeviceMetricsOverride",
    {
        "width": 390,
        "height": 844,
        "deviceScaleFactor": 3,
        "mobile": True,
        "screenWidth": 390,
        "screenHeight": 844,
    },
)
c.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
print("device metrics: 390x844 dpr3 mobile=True  touch=on")


def goto(url, settle=3.0):
    c.send("Page.navigate", {"url": url})
    c.drain_events(settle)


def snap(name):
    return c.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})


# --- 1. Load the app root ---------------------------------------------------
goto(f"{BASE}/#/pages/vip/vip", 4.0)
time.sleep(1)

info = c.eval(
    """(() => ({
        url: location.href,
        title: document.title,
        ua: navigator.userAgent,
        vw: window.innerWidth, vh: window.innerHeight, dpr: devicePixelRatio,
        hasTouch: 'ontouchstart' in window,
        bodyText: (document.body.innerText||'').slice(0,600),
        pageCount: document.querySelectorAll('uni-page').length,
        pages: [...document.querySelectorAll('uni-page')].map(e=>e.getAttribute('data-page')),
    }))()"""
)
OUT["root"] = info
print("\n=== 1. APP ROOT ===")
print(json.dumps(info, ensure_ascii=False, indent=2)[:1500])

# screenshot
shot = snap("vip")
if "data" in shot:
    import base64

    open("01-vip-mobile.png", "wb").write(base64.b64decode(shot["data"]))
    print("saved 01-vip-mobile.png")

c.close()
