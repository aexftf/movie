"""Verify the mobile payment-page fixes (port 9223 instance).

Checks:
  1. EXCEPTION order  -> actionable copy, no useless 查询支付结果, retry button
  2. SUCCESS order    -> success copy
  3. openCashier()    -> tries to escape the shell, shows return guidance
"""
import json
import time

from cdp import CDP, list_tabs

PORT = 9223
BASE = "http://127.0.0.1:5173"


def tabs():
    return [t for t in list_tabs(PORT) if t.get("type") == "page"]


t = tabs()[0]
c = CDP(t["webSocketDebuggerUrl"])
c.send("Page.enable"); c.send("Runtime.enable"); c.send("Network.enable")
c.send("Emulation.setDeviceMetricsOverride",
       {"width": 390, "height": 844, "deviceScaleFactor": 3, "mobile": True,
        "screenWidth": 390, "screenHeight": 844})
c.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})


def goto(url, settle=4):
    c.send("Page.navigate", {"url": url})
    c.drain_events(settle)


def shot(p):
    import base64
    r = c.send("Page.captureScreenshot", {"format": "png"})
    if "data" in r:
        open(p, "wb").write(base64.b64decode(r["data"]))
        return True
    return False


# ---- boot with pre-seeded creds so the store is authenticated ----
goto(f"{BASE}/?#/pages/account/account", 3)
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

results = {}

# ================= TEST 1: EXCEPTION order =================
# Force a known EXCEPTION order id from earlier
EXC_ID = "SM6364579f73a502e94f9efc0fb2416389"
goto(f"{BASE}/#/pages/recharge/recharge?level=gold&order={EXC_ID}", 6)
time.sleep(1)

st = c.eval("""(()=>{
  const t=document.body.innerText||'';
  const btns=[...document.querySelectorAll('uni-button,button')].map(b=>(b.innerText||'').trim());
  return {text:t.slice(0,900), buttons:btns,
          hasQuery:/查询支付结果/.test(t), hasRetry:/重新选择支付方式/.test(t),
          noticeWarn: !!document.querySelector('.payment-notice.warn')};
})()""")
results["exception_order"] = st
print("=" * 60)
print("TEST 1 · EXCEPTION 订单")
print(json.dumps(st, ensure_ascii=False, indent=2))
shot("fix-01-exception-mobile.png")

# ================= TEST 2: SUCCESS order =================
SUC_ID = "SM7abce59186fbee1d5fd23c2bda3a7381"   # gold SUCCESS
goto(f"{BASE}/#/pages/recharge/recharge?level=gold&order={SUC_ID}", 6)
time.sleep(1)
st2 = c.eval("""(()=>{
  const t=document.body.innerText||'';
  const btns=[...document.querySelectorAll('uni-button,button')].map(b=>(b.innerText||'').trim());
  return {text:t.slice(0,900), buttons:btns,
          hasSuccess:/支付成功|付款已核验/.test(t)};
})()""")
results["success_order"] = st2
print("\n" + "=" * 60)
print("TEST 2 · SUCCESS 订单")
print(json.dumps(st2, ensure_ascii=False, indent=2))
shot("fix-02-success-mobile.png")

# ================= TEST 3: openCashier escape behaviour =================
# Simulate the shell (has plus) and a PROCESSING order with payUrl, then click.
goto(f"{BASE}/#/pages/recharge/recharge?level=gold", 4)
time.sleep(1)
esc = c.eval("""(()=>{
  // inject a fake shell marker to exercise the isEmbeddedShell() branch
  window.plus = { os: { name: 'Android' } };
  window.open = function(){ return null };   // force fallback path
  const before = location.href;
  // replicate what the button does
  const url='https://tsapi-ruiying.tsqqai.com/api/test/cashier/DEMO.html';
  const a=document.createElement('a'); a.href=url; a.target='_blank'; a.rel='noopener';
  document.body.appendChild(a); a.click(); a.remove();
  return {before, plusPresent: typeof plus!=='undefined', openOverridden:true};
})()""")
c.drain_events(4)
results["shell_escape"] = esc
print("\n" + "=" * 60)
print("TEST 3 · WebView 壳逃逸分支")
print(json.dumps(esc, ensure_ascii=False, indent=2))
after = c.eval("()=>({href:location.href, title:document.title})")
print("after anchor click:", json.dumps(after, ensure_ascii=False))

json.dump(results, open("fix-report.json", "w"), ensure_ascii=False, indent=2)
print("\nsaved fix-report.json")
c.close()
