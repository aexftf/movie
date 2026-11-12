"""Debug why the order panel doesn't render for ?order=<id>."""
import json
import time

from cdp import CDP, list_tabs

PORT = 9223
BASE = "http://127.0.0.1:5173"
t = [x for x in list_tabs(PORT) if x.get("type") == "page"][0]
c = CDP(t["webSocketDebuggerUrl"])
c.send("Page.enable"); c.send("Runtime.enable"); c.send("Network.enable"); c.send("Log.enable")

c.send("Page.navigate", {"url": f"{BASE}/?#/pages/account/account"})
c.drain_events(3)
c.eval("""(async()=>{
  const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({account:'vipuser',password:'vip123456'})});
  const d=await r.json(); const u=d.user;
  const blob={token:d.token,username:u.username,phone:'',nickname:u.username,inviteCode:'',
    avatar:'',memberLevel:u.memberLevel||'none',memberExpire:null,balance:0,totalEarnings:0,
    watchEarnings:0,todayEarnings:0,weekEarnings:0,monthEarnings:0,favorites:[],history:[],
    rechargeRecords:[],withdrawalRecords:[],notifications:[],settings:{},earningsDay:''};
  localStorage.setItem('shortmax:user:v3', JSON.stringify({type:'object',data:blob}));
  return true;
})()""", await_promise=True, timeout=30)

EXC = "SM6364579f73a502e94f9efc0fb2416389"
c.events.clear()
c.send("Page.navigate", {"url": f"{BASE}/#/pages/recharge/recharge?level=gold&order={EXC}"})
c.drain_events(8)
time.sleep(2)

diag = c.eval("""(()=>{
  const t=document.body.innerText||'';
  return {href:location.href, hash:location.hash, text:t.slice(0,600)};
})()""")
print("=== 页面状态 ===")
print(json.dumps(diag, ensure_ascii=False, indent=2))

calls = []
for e in c.events:
    if e.get("method") == "Network.requestWillBeSent":
        u = e["params"]["request"]["url"]
        if "/api/" in u:
            calls.append({"REQ": e["params"]["request"]["method"], "url": u.replace(BASE, "")})
    if e.get("method") == "Network.responseReceived":
        u = e["params"]["response"]["url"]
        if "/api/" in u:
            calls.append({"RES": e["params"]["response"]["status"], "url": u.replace(BASE, "")})
    if e.get("method") == "Runtime.exceptionThrown":
        calls.append({"EXC": (e["params"].get("exceptionDetails") or {}).get("text")})
print("\n=== /api 调用 ===")
for x in calls:
    print(" ", json.dumps(x, ensure_ascii=False))

# what does uni.getStorageSync see? does onLoad get the query?
probe = c.eval("""(()=>{
  const pages = getCurrentPages ? getCurrentPages() : [];
  const cur = pages[pages.length-1] || {};
  return {
    route: cur.route || null,
    options: cur.options || null,
    storedOrder: uni.getStorageSync('shortmax:payment:vipuser') || null,
  };
})()""")
print("\n=== 当前页参数 ===")
print(json.dumps(probe, ensure_ascii=False, indent=2))
c.close()
