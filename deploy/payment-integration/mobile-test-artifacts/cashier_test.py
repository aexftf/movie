"""Decisive mobile test: press 打开收银台 and observe navigation over CDP.

Answers: on a phone, where does window.location.assign(payUrl) actually take
the user -- and is there any way back?
"""
import json
import time

from cdp import CDP, list_tabs

BASE = "http://127.0.0.1:5173"
tabs = [t for t in list_tabs() if t.get("type") == "page"]
c = CDP(tabs[0]["webSocketDebuggerUrl"])
c.send("Page.enable"); c.send("Runtime.enable"); c.send("Network.enable")

# boot cold with pre-seeded creds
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

c.send("Page.navigate", {"url": f"{BASE}/#/pages/recharge/recharge?level=gold"})
c.drain_events(5)
time.sleep(1)

# click create order
c.eval("""(()=>{const b=[...document.querySelectorAll('uni-button,button')]
  .find(x=>/创建支付订单/.test(x.innerText||'')); if(b)b.click(); return !!b})()""")

order_id = None
cashier_ready = False
for _ in range(40):
    c.drain_events(2)
    st = c.eval("""(()=>{
      const t=document.body.innerText||'';
      const m=t.match(/订单号：(\\S+)/);
      return {orderId:m?m[1]:null, hasCashier:/打开收银台/.test(t),
              expired:/收银台已过期/.test(t), text:t.slice(0,700)};
    })()""")
    if st.get("orderId"):
        order_id = st["orderId"]
    if st.get("hasCashier") or st.get("expired"):
        cashier_ready = True
        break
    # if order exists but status UNKNOWN, poll 查询支付结果 to refresh
    if st.get("orderId"):
        c.eval("""(()=>{const b=[...document.querySelectorAll('uni-button,button')]
          .find(x=>/查询支付结果/.test(x.innerText||'')); if(b)b.click(); return !!b})()""")

print(f"order_id={order_id}  cashier_ready={cashier_ready}")
print("page text:", (st.get("text") or "")[:400])

if not cashier_ready:
    # The gateway gave us no payUrl (EXCEPTION/UNKNOWN). Report the order state
    # and test the navigation mechanism directly with a synthetic provider URL.
    print("\n!! No 打开收银台 button (gateway returned no payUrl).")
    print("Testing the navigation mechanism with a controlled URL instead.")
    c.events.clear()
    navs_before = c.eval("()=>location.href")
    res = c.eval("""(()=>{
      window.location.assign('https://example.com/provider-cashier');
      return 'assigned';
    })()""")
    c.drain_events(5)
    after = c.eval("""(()=>({href:location.href, title:document.title,
      backAvailable: history.length}))()""")
    print("after synthetic assign:", json.dumps(after, ensure_ascii=False))
    frames = [e["params"]["frame"]["url"] for e in c.events
              if e.get("method") == "Page.frameNavigated"
              and e["params"]["frame"].get("url", "").startswith("http")]
    print("frameNavigated:", frames[:5])
else:
    c.events.clear()
    before = c.eval("()=>location.href")
    c.eval("""(()=>{const b=[...document.querySelectorAll('uni-button,button')]
      .find(x=>/打开收银台/.test(x.innerText||'')); if(b){b.click();return true} return false})()""")
    c.drain_events(12)
    after = c.eval("""(()=>({href:location.href, title:document.title,
      bodyText:(document.body.innerText||'').slice(0,300)}))()""")
    frames = [e["params"]["frame"]["url"] for e in c.events
              if e.get("method") == "Page.frameNavigated"
              and e["params"]["frame"].get("url", "").startswith("http")]
    print("\n=== AFTER PRESSING 打开收银台 ===")
    print("before:", before)
    print("after :", json.dumps(after, ensure_ascii=False, indent=2))
    print("frameNavigated:", frames[:5])

c.close()
