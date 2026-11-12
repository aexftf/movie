"""Trace why ensureLogin() blocks despite seeded storage."""
import json
import time

from cdp import CDP, list_tabs

BASE = "http://127.0.0.1:5173"
tabs = [t for t in list_tabs() if t.get("type") == "page"]
c = CDP(tabs[0]["webSocketDebuggerUrl"])
c.send("Page.enable"); c.send("Runtime.enable"); c.send("Log.enable")

c.send("Page.navigate", {"url": f"{BASE}/#/pages/account/account"})
c.drain_events(4)

# seed exactly like uni.setStorageSync would
c.eval("""(async()=>{
  const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({account:'vipuser',password:'vip123456'})});
  const d=await r.json();
  const u=d.user;
  const blob={token:d.token,username:u.username,phone:u.phone||'',nickname:u.nickname||u.username,
    inviteCode:u.inviteCode||'',avatar:u.avatar||'',memberLevel:u.memberLevel||'none',
    memberExpire:u.memberExpire||null,balance:0,totalEarnings:0,favorites:[],history:[],
    rechargeRecords:[],withdrawalRecords:[],notifications:[],settings:{},earningsDay:''};
  localStorage.setItem('shortmax:user:v3', JSON.stringify({type:'object',data:blob}));
  window.__rawToken = d.token;
  return {token:d.token.slice(0,16)};
})()""", await_promise=True, timeout=30)

time.sleep(0.5)

# Reload the SPA and inspect what the store actually loaded
c.send("Page.navigate", {"url": f"{BASE}/#/pages/recharge/recharge?level=gold"})
c.drain_events(4)
time.sleep(1)

diag = c.eval("""(()=>{
  const raw = localStorage.getItem('shortmax:user:v3');
  let parsed=null, err=null;
  try{ parsed = JSON.parse(raw) }catch(e){ err=String(e) }
  // uni.getStorageSync un-wraps {type,data}
  let viaUni=null, uniErr=null;
  try{ viaUni = uni.getStorageSync('shortmax:user:v3') }catch(e){ uniErr=String(e) }
  const s = viaUni||{};
  const tok = String(s.token||'');
  return {
    rawExists: !!raw,
    rawPrefix: raw? raw.slice(0,80) : null,
    parsedType: parsed? parsed.type : null,
    uniGetType: typeof viaUni,
    uniTokenPrefix: tok.slice(0,18),
    uniUsername: s.username||null,
    // replicate the store's guard from user.ts:57
    wouldStoreAccept: Boolean(tok && !tok.startsWith('mock-token') && !tok.startsWith('token-U')),
    storeLevel: s.memberLevel||null,
  };
})()""")
print("=== STORE LOAD DIAGNOSTIC ===")
print(json.dumps(diag, ensure_ascii=False, indent=2))

# Now click create-order and capture the auth header actually sent
c.events.clear()
c.eval("""(()=>{const b=[...document.querySelectorAll('uni-button,button')]
  .find(x=>/创建支付订单/.test(x.innerText||'')); if(b)b.click(); return !!b})()""")
c.drain_events(6)

reqs = []
for e in c.events:
    if e.get("method") == "Network.requestWillBeSent":
        r = e["params"]["request"]
        if "/api/" in r["url"]:
            hdrs = r.get("headers", {})
            reqs.append({
                "method": r["method"],
                "url": r["url"].replace("http://127.0.0.1:5173", ""),
                "auth": hdrs.get("Authorization") or hdrs.get("authorization"),
            })
print("\n=== /api CALLS AFTER CLICK ===")
print(json.dumps(reqs, ensure_ascii=False, indent=2))
c.close()
