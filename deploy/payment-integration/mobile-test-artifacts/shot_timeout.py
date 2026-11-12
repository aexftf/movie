import json, time, base64
from cdp import CDP, list_tabs
PORT=9223; BASE="http://127.0.0.1:5173"
t=[x for x in list_tabs(PORT) if x.get("type")=="page"][0]
c=CDP(t["webSocketDebuggerUrl"]); c.send("Page.enable"); c.send("Runtime.enable")
c.send("Page.navigate",{"url":"about:blank"}); c.drain_events(1.5)
c.send("Page.navigate",{"url":f"{BASE}/#/pages/recharge/recharge?level=gold&order=SM50756c8839814a46a06046f05db20e86"})
# wait patiently until the panel replaces 处理中
for i in range(20):
    c.drain_events(2)
    r=c.eval("""(()=>{const t=document.body.innerText||'';
      const b=[...document.querySelectorAll('uni-button,button')].map(x=>(x.innerText||'').trim());
      return {busy:/处理中/.test(t), text:t.slice(0,600), buttons:b, warn:!!document.querySelector('.payment-notice.warn')}})()""")
    if r and not r.get("busy"): break
print("=== TIMEOUT（等待渲染完成）===")
print(json.dumps(r,ensure_ascii=False,indent=2))
sh=c.send("Page.captureScreenshot",{"format":"png"})
if "data" in sh: open("fix-03-timeout.png","wb").write(base64.b64decode(sh["data"]))
c.close()
