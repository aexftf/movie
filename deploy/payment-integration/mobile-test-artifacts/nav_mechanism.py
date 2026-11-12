"""Prove what window.location.assign(payUrl) does on a phone.

The gateway returned EXCEPTION (no payUrl), so we exercise the exact same
mechanism the app uses (recharge.vue:68) against a real provider URL that we
already verified earlier in this engagement.

Key question for the Android WebView shell (MainActivity.java):
  shouldOverrideUrlLoading returns false for http/https
  => an http/https navigation stays INSIDE the WebView
  => is there any way back to the app from the provider page?
"""
import json
import time

from cdp import CDP, list_tabs

BASE = "http://127.0.0.1:5173"
PROVIDER = "https://tsapi-ruiying.tsqqai.com/api/test/cashier/TESTMOBILE123.html"

tabs = [t for t in list_tabs() if t.get("type") == "page"]
c = CDP(tabs[0]["webSocketDebuggerUrl"])
c.send("Page.enable"); c.send("Runtime.enable"); c.send("Network.enable")

# load the app so we're on the same origin
c.send("Page.navigate", {"url": f"{BASE}/#/pages/recharge/recharge?level=gold"})
c.drain_events(4)
time.sleep(1)

before = c.eval("""(()=>({href:location.href, title:document.title,
  isWebViewShell: typeof plus!=='undefined' || /Html5Plus/i.test(navigator.userAgent)}))()""")
print("=== BEFORE ===", json.dumps(before, ensure_ascii=False))

# Exercise THE EXACT CALL the app makes at recharge.vue line 68
c.events.clear()
rec = c.eval(f"""(()=>{{
  window.location.assign({PROVIDER!r});
  return 'assigned';
}})()""")
print("call result:", rec)

c.drain_events(15)
after = c.eval("""(()=>({href:location.href, title:document.title,
  readyState:document.readyState,
  bodyText:(document.body.innerText||'').slice(0,400),
  historyLen:history.length}))()""")
print("\n=== AFTER location.assign(provider) ===")
print(json.dumps(after, ensure_ascii=False, indent=2))

frames = [e["params"]["frame"]["url"] for e in c.events
          if e.get("method") == "Page.frameNavigated"
          and e["params"]["frame"].get("url", "").startswith("http")]
print("\nframeNavigated events:", json.dumps(frames[:5], ensure_ascii=False))

resp = []
for e in c.events:
    if e.get("method") == "Network.responseReceived":
        r = e["params"]["response"]
        if "tsapi-ruiying" in r["url"] or "onepaycheckout" in r["url"]:
            resp.append({"status": r["status"], "mime": r.get("mimeType"), "url": r["url"][:110]})
print("\nprovider responses:", json.dumps(resp[:6], ensure_ascii=False, indent=2))

# Can the user get back? history.back() is the ONLY in-page affordance.
back = c.eval("""(()=>{ history.back(); return 'back-called' })()""")
c.drain_events(4)
after_back = c.eval("()=>({href:location.href, title:document.title})")
print("\n=== AFTER history.back() ===", json.dumps(after_back, ensure_ascii=False))

c.close()
