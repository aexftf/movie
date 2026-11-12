"""Seed storage BEFORE the SPA boots, then run the full flow.

This mirrors a real returning phone user: credentials already in storage when
the app cold-starts. If this works, the earlier block was purely a test artifact
(store instantiated before the seed), not an app bug.
"""
import json
import time

from cdp import CDP, list_tabs

BASE = "http://127.0.0.1:5173"
tabs = [t for t in list_tabs() if t.get("type") == "page"]
c = CDP(tabs[0]["webSocketDebuggerUrl"])
c.send("Page.enable"); c.send("Runtime.enable"); c.send("Network.enable"); c.send("Log.enable")

# 1) go to a blank same-origin page so localStorage is writable for this origin
c.send("Page.navigate", {"url": f"{BASE}/?#/pages/account/account"})
c.drain_events(3)

# 2) pre-seed storage (before navigating to the real route)
seed = c.eval("""(async()=>{
  const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({account:'vipuser',password:'vip123456'})});
  const d=await r.json();
  const u=d.user;
  const blob={token:d.token,username:u.username,phone:u.phone||'',nickname:u.nickname||u.username,
    inviteCode:u.inviteCode||'',avatar:u.avatar||'',memberLevel:u.memberLevel||'none',
    memberExpire:u.memberExpire||null,balance:0,totalEarnings:0,watchEarnings:0,
    todayEarnings:0,weekEarnings:0,monthEarnings:0,favorites:[],history:[],
    rechargeRecords:[],withdrawalRecords:[],notifications:[],settings:{},earningsDay:''};
  localStorage.setItem('shortmax:user:v3', JSON.stringify({type:'object',data:blob}));
  return {seeded:true, username:u.username, level:u.memberLevel};
})()""", await_promise=True, timeout=30)
print("=== PRE-SEED ===", json.dumps(seed, ensure_ascii=False))

# 3) now do a REAL full page load of the recharge route (store boots with token)
c.send("Page.navigate", {"url": f"{BASE}/#/pages/recharge/recharge?level=gold"})
c.drain_events(5)
time.sleep(1)

who = c.eval("""(()=>{const s=uni.getStorageSync('shortmax:user:v3')||{};
  return {username:s.username||null, tokenLen:String(s.token||'').length}})()""")
print("=== WHOAMI ===", json.dumps(who, ensure_ascii=False))

# 4) click 创建支付订单
c.events.clear()
c.eval("""(()=>{const b=[...document.querySelectorAll('uni-button,button')]
  .find(x=>/创建支付订单/.test(x.innerText||'')); if(b)b.click(); return !!b})()""")

# wait for order panel (gateway can be slow)
order = None
for _ in range(30):
    c.drain_events(2)
    order = c.eval("""(()=>{const t=document.body.innerText||'';
      return {hasPanel:/订单号/.test(t), hasCashier:/打开收银台/.test(t),
              modal:/需要登录/.test(t), text:t.slice(0,600)}})()""")
    if order.get("hasPanel") or order.get("modal"):
        break

print("\n=== AFTER CLICK 创建支付订单 ===")
print(json.dumps(order, ensure_ascii=False, indent=2))

api = []
for e in c.events:
    if e.get("method") == "Network.requestWillBeSent":
        r = e["params"]["request"]
        if "/api/payments" in r["url"]:
            api.append({"m": r["method"], "u": r["url"].replace(BASE, "")})
    if e.get("method") == "Network.responseReceived":
        r = e["params"]["response"]
        if "/api/payments" in r["url"]:
            api.append({"status": r["status"], "u": r["url"].replace(BASE, "")})
print("\n=== /api/payments TRAFFIC ===")
for a in api:
    print(" ", a)

c.close()
