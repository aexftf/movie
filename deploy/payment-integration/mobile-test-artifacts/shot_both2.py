import json, time, base64
from cdp import CDP, list_tabs
PORT=9223; BASE="http://127.0.0.1:5173"
t=[x for x in list_tabs(PORT) if x.get("type")=="page"][0]
c=CDP(t["webSocketDebuggerUrl"]); c.send("Page.enable"); c.send("Runtime.enable")

def goto(url, settle=7):
    # force a genuine document reload so onLoad re-runs with the new query
    c.send("Page.navigate", {"url": "about:blank"}); c.drain_events(1.5)
    c.send("Page.navigate", {"url": url}); c.drain_events(settle); time.sleep(1.5)

def shot(p):
    r=c.send("Page.captureScreenshot",{"format":"png"})
    if "data" in r: open(p,"wb").write(base64.b64decode(r["data"])); return True
    return False

def panel():
    return c.eval("""(()=>{const t=document.body.innerText||'';
      const b=[...document.querySelectorAll('uni-button,button')].map(x=>(x.innerText||'').trim());
      return {text:t.slice(0,800), buttons:b, warn:!!document.querySelector('.payment-notice.warn')}})()""")

CASES=[("EXCEPTION","SM6364579f73a502e94f9efc0fb2416389","fix-01-exception.png"),
       ("SUCCESS","SM7abce59186fbee1d5fd23c2bda3a7381","fix-02-success.png"),
       ("TIMEOUT","SM50756c8839814a46a06046f05db20e86","fix-03-timeout.png")]
for name,oid,png in CASES:
    goto(f"{BASE}/#/pages/recharge/recharge?level=gold&order={oid}")
    r=panel()
    print("="*56); print(f"=== {name} ({oid[:20]}…) ===")
    print(json.dumps(r,ensure_ascii=False,indent=2))
    shot(png)
c.close()
