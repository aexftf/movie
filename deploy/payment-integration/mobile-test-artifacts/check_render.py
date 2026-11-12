import json, time
from cdp import CDP, list_tabs
PORT=9223; BASE="http://127.0.0.1:5173"
t=[x for x in list_tabs(PORT) if x.get("type")=="page"][0]
c=CDP(t["webSocketDebuggerUrl"]); c.send("Page.enable"); c.send("Runtime.enable"); c.send("Log.enable")
# read current page (already on the exc order)
out=c.eval("""(()=>{
  const t=document.body.innerText||'';
  return {href:location.href, text:t.slice(0,700)};
})()""")
print("=== 当前渲染 ==="); print(json.dumps(out, ensure_ascii=False, indent=2))
# read console errors
errs=[e for e in c.events if e.get("method")=="Runtime.exceptionThrown"]
print("\n=== 页面异常 ===")
for e in errs[-5:]:
    d=e["params"].get("exceptionDetails") or {}
    print(" ", d.get("text"), (d.get("exception") or {}).get("description","")[:300])
# read logs from console API
logs=[e for e in c.events if e.get("method")=="Runtime.consoleAPICalled"]
print("\n=== console 输出 ===")
for e in logs[-10:]:
    p=e["params"]
    txt=" ".join(str(a.get("value") or a.get("description") or "") for a in p.get("args",[]))
    if txt.strip(): print(" ", p.get("type"), txt[:200])
c.close()
