<template><AdminLayout active="autoreply" title="客服自动回复"><view class="panel">
  <h1>客服自动回复</h1>
  <p>开启后，用户发来消息由服务端自动回复，不依赖这个页面是否打开；人工客服随时可以接管。</p>

  <view class="master">
    <label>总开关</label>
    <switch :checked="cfg.enabled" @change="cfg.enabled=$event.detail.value"/>
    <text :class="cfg.enabled?'on':'off'">{{cfg.enabled?'已开启':'已关闭'}}</text>
  </view>
  <p class="warn">关闭总开关时，以下所有配置都会保留，只是不生效。首次使用建议先「试跑」再打开。</p>

  <section>
    <h2>1. 欢迎语</h2>
    <label class="inline">启用 <switch :checked="cfg.welcome.enabled" @change="cfg.welcome.enabled=$event.detail.value"/></label>
    <textarea v-model="cfg.welcome.text" maxlength="500" placeholder="用户打开客服页时显示的第一条消息"/>
    <p class="hint">用户每次打开客服页都会看到，留空则不显示。</p>
  </section>

  <section>
    <h2>2. 非工作时间自动回复</h2>
    <label class="inline">启用 <switch :checked="cfg.offHours.enabled" @change="cfg.offHours.enabled=$event.detail.value"/></label>
    <view class="row"><input class="time" v-model="cfg.offHours.start" placeholder="12:00"/><text>至</text><input class="time" v-model="cfg.offHours.end" placeholder="24:00"/><text class="hint">（北京时间，支持跨天如 22:00 至 08:00）</text></view>
    <textarea v-model="cfg.offHours.text" maxlength="500" placeholder="非工作时间收到消息时的自动回复"/>
    <p class="hint">处于非工作时间时，优先回这条，不再匹配下面的关键词规则。</p>
  </section>

  <section>
    <h2>3. 关键词规则</h2>
    <p class="hint">按下面的顺序匹配，命中第一条即回复（最多 50 条）。规则放在前面的优先。</p>
    <view v-for="(rule,index) in cfg.rules" :key="rule.id" class="rule">
      <view class="rule-head">
        <b>规则 {{index+1}}</b>
        <label class="inline"><switch :checked="rule.enabled" @change="rule.enabled=$event.detail.value"/>启用</label>
        <button class="mini ghost" @click="moveRule(index,-1)" v-if="index>0">上移</button>
        <button class="mini danger" @click="removeRule(index)">删除</button>
      </view>
      <input v-model="rule.name" maxlength="40" placeholder="规则名称（仅后台显示），如：怎么充值"/>
      <input v-model="rule.keywordsText" maxlength="600" placeholder="关键词，用逗号分隔，如：充值,付款,怎么付钱,pay"/>
      <view class="row">
        <text>匹配方式</text>
        <view class="seg"><text :class="{sel:rule.match==='any'}" @click="rule.match='any'">任一关键词</text><text :class="{sel:rule.match==='all'}" @click="rule.match='all'">全部关键词</text></view>
        <text>冷却</text><input class="num" type="number" v-model="rule.cooldownMinutes"/><text>分钟</text>
      </view>
      <textarea v-model="rule.reply" maxlength="1000" placeholder="命中后自动回复的内容"/>
      <p class="hint">冷却 0 分钟表示每次都回；填 30 表示同一用户 30 分钟内只回一次。</p>
    </view>
    <button class="mini" @click="addRule" v-if="cfg.rules.length<50">+ 添加规则</button>
  </section>

  <section>
    <h2>4. 兜底回复</h2>
    <label class="inline">启用 <switch :checked="cfg.fallback.enabled" @change="cfg.fallback.enabled=$event.detail.value"/></label>
    <textarea v-model="cfg.fallback.text" maxlength="500" placeholder="没有任何规则命中时的自动回复"/>
    <view class="row"><text>冷却</text><input class="num" type="number" v-model="cfg.fallback.cooldownMinutes"/><text>分钟</text></view>
    <p class="hint">建议开启并设置较长冷却，避免像机器人刷屏。</p>
  </section>

  <section>
    <h2>5. 人工接管</h2>
    <view class="row"><text>人工客服最近</text><input class="num" type="number" v-model="cfg.humanTakeoverMinutes"/><text>分钟内回过消息，则暂停自动回复</text></view>
    <p class="hint">避免人工正在沟通时机器人插话。填 0 表示不启用该保护。</p>
  </section>

  <section>
    <h2>试跑</h2>
    <p class="hint">输入一句用户可能发的话，看看会命中哪条规则。用当前页面未保存的草稿试跑，不会影响线上。</p>
    <view class="row"><input class="sample" v-model="sample" placeholder="例如：怎么充值？"/><button class="mini" :disabled="probing" @click="probe">{{probing?'试跑中…':'试跑'}}</button></view>
    <view v-if="probeResult" class="probe" :class="{hit:probeResult.matched}"><b>{{probeResult.label||'无匹配'}}</b><text v-if="probeResult.reply">{{probeResult.reply}}</text><text v-else>这条消息不会触发任何自动回复。</text></view>
  </section>

  <text class="error">{{error}}</text>
  <button class="save" :disabled="busy||!loaded" @click="save">{{busy?'保存中…':'保存配置'}}</button>
  <p>保存后立即生效，无需重启服务。</p>
</view></AdminLayout></template>
<script setup lang="ts">
import {ref,reactive,onMounted} from 'vue'
import AdminLayout from '../../components/AdminLayout.vue'
import {adminHeaders} from '../../utils/access'

function blank(){return{enabled:false,welcome:{enabled:true,text:''},offHours:{enabled:false,start:'12:00',end:'24:00',text:''},rules:[] as any[],fallback:{enabled:false,text:'',cooldownMinutes:30},humanTakeoverMinutes:10}}
const cfg=reactive<any>(blank()),busy=ref(false),loaded=ref(false),error=ref(''),sample=ref(''),probing=ref(false),probeResult=ref<any>(null)
let seed=0
const nextId=()=>'R'+Date.now().toString(36)+(++seed)

function fill(data:any){
  const base=blank()
  const d=data&&typeof data==='object'?data:{}
  cfg.enabled=d.enabled===true
  const w=d.welcome||{};cfg.welcome.enabled=w.enabled!==false;cfg.welcome.text=String(w.text||'')
  const o=d.offHours||{};cfg.offHours.enabled=o.enabled===true;cfg.offHours.start=String(o.start||base.offHours.start);cfg.offHours.end=String(o.end||base.offHours.end);cfg.offHours.text=String(o.text||'')
  cfg.rules=(Array.isArray(d.rules)?d.rules:[]).map((r:any)=>({id:String(r.id||nextId()),enabled:r.enabled!==false,name:String(r.name||''),match:r.match==='all'?'all':'any',keywordsText:(Array.isArray(r.keywords)?r.keywords:[]).join(','),reply:String(r.reply||''),cooldownMinutes:Number(r.cooldownMinutes||0)}))
  const f=d.fallback||{};cfg.fallback.enabled=f.enabled===true;cfg.fallback.text=String(f.text||'');cfg.fallback.cooldownMinutes=Number(f.cooldownMinutes||0)
  cfg.humanTakeoverMinutes=Number(d.humanTakeoverMinutes||0)
}

function payload(){
  const num=(v:any)=>{const n=Number(v);return Number.isFinite(n)&&n>=0?n:0}
  return{enabled:cfg.enabled===true,
    welcome:{enabled:cfg.welcome.enabled!==false,text:String(cfg.welcome.text||'').trim()},
    offHours:{enabled:cfg.offHours.enabled===true,start:String(cfg.offHours.start||'').trim(),end:String(cfg.offHours.end||'').trim(),text:String(cfg.offHours.text||'').trim()},
    rules:cfg.rules.map((r:any)=>({id:r.id,enabled:r.enabled!==false,name:String(r.name||'').trim(),match:r.match==='all'?'all':'any',
      keywords:String(r.keywordsText||'').split(/[,，、\s]+/).map((x:string)=>x.trim()).filter(Boolean),
      reply:String(r.reply||'').trim(),cooldownMinutes:num(r.cooldownMinutes)})),
    fallback:{enabled:cfg.fallback.enabled===true,text:String(cfg.fallback.text||'').trim(),cooldownMinutes:num(cfg.fallback.cooldownMinutes)},
    humanTakeoverMinutes:num(cfg.humanTakeoverMinutes)}
}

function addRule(){cfg.rules.push({id:nextId(),enabled:true,name:'',match:'any',keywordsText:'',reply:'',cooldownMinutes:0})}
function removeRule(index:number){cfg.rules.splice(index,1)}
function moveRule(index:number,delta:number){const to=index+delta;if(to<0||to>=cfg.rules.length)return;const [item]=cfg.rules.splice(index,1);cfg.rules.splice(to,0,item)}

async function probe(){
  if(probing.value)return
  probeResult.value=null;error.value=''
  if(!String(sample.value||'').trim()){error.value='请先输入一句测试消息';return}
  probing.value=true
  try{
    const r=await fetch('/api/admin/auto-reply/preview',{method:'POST',headers:{'Content-Type':'application/json',...adminHeaders()},body:JSON.stringify({text:String(sample.value).trim(),config:payload()})})
    const d=await r.json();if(!r.ok)throw Error(d.error||'试跑失败')
    probeResult.value=d
  }catch(e:any){error.value=e.message}finally{probing.value=false}
}

async function save(){
  if(busy.value)return
  error.value='';probeResult.value=null;busy.value=true
  try{
    const r=await fetch('/api/admin/auto-reply',{method:'POST',headers:{'Content-Type':'application/json',...adminHeaders()},body:JSON.stringify(payload())})
    const d=await r.json();if(!r.ok)throw Error(d.error||'保存失败')
    fill(d.config)
    uni.showToast({title:cfg.enabled?'已保存并开启':'已保存（未开启）',icon:'success'})
  }catch(e:any){error.value=e.message}finally{busy.value=false}
}

onMounted(async()=>{
  try{
    const r=await fetch('/api/admin/auto-reply',{cache:'no-store',headers:{...adminHeaders()}})
    if(!r.ok){const d=await r.json().catch(()=>({}));throw Error(d.error||'读取配置失败')}
    fill((await r.json()).config);loaded.value=true
  }catch(e:any){error.value=e.message}
})
</script>
<style scoped>
.panel{max-width:900px;background:white;padding:28px;border-radius:14px;border:1px solid #e4e8ef}
h1{font-size:25px;margin:0 0 8px}p{color:#8190a5;font-size:13px;line-height:1.8}
.master{display:flex;align-items:center;gap:16px;margin:22px 0 8px;padding:18px;background:#f7f9fc;border-radius:12px}
.master label{font-weight:600;font-size:15px}.master .on{color:#2f9e6b;font-weight:600}.master .off{color:#9aa7b8}
.warn{background:#fff7e2;color:#926919;padding:12px 16px;border-radius:10px}
section{margin-top:26px;padding-top:22px;border-top:1px dashed #e4e8ef}
h2{font-size:17px;margin:0 0 12px}
label.inline{display:inline-flex;align-items:center;gap:8px;margin:0 18px 12px 0;font-size:13px;color:#4d5c72}
textarea{box-sizing:border-box;width:100%;min-height:96px;padding:14px;border:1px solid #d8dfe9;border-radius:10px;font-size:14px;margin-top:8px;background:#fcfdff}
input{box-sizing:border-box;width:100%;height:44px;padding:0 12px;border:1px solid #d8dfe9;border-radius:9px;font-size:14px;margin-top:8px;background:#fcfdff}
input.time{width:88px;text-align:center;margin:0}input.num{width:80px;text-align:center;margin:0}input.sample{flex:1;margin:0}
.hint{font-size:12px;color:#93a1b5;margin:8px 0 0}
.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:10px;font-size:13px;color:#4d5c72}
.rule{margin-top:14px;padding:18px;background:#f7f9fc;border-radius:12px;border:1px solid #e8edf4}
.rule-head{display:flex;align-items:center;gap:14px;margin-bottom:6px}.rule-head b{font-size:15px}
.seg{display:flex;border:1px solid #d8dfe9;border-radius:8px;overflow:hidden}
.seg text{padding:7px 12px;cursor:pointer;background:white;font-size:12px;color:#6b7c93}
.seg text.sel{background:#dfb54d;color:#392a0b;font-weight:600}
button{border:none;border-radius:9px;cursor:pointer;font-size:14px}
button.mini{width:auto;padding:7px 14px;font-size:12px;background:#e8eef8;color:#3a5273;margin-top:10px}
button.ghost{background:#eef1f6;color:#6b7c93}
button.danger{background:#fdeaea;color:#c0453f;margin-left:auto}
button.save{display:block;width:100%;margin:26px 0 0;padding:14px;background:#dfb54d;color:#392a0b;font-size:15px;font-weight:600}
button[disabled]{opacity:.55;cursor:not-allowed}
.probe{margin-top:12px;padding:16px;border-radius:10px;background:#f1f4f9;display:flex;flex-direction:column;gap:8px;font-size:13px;color:#5a6b82}
.probe.hit{background:#eaf7f0;color:#22684a}.probe b{font-size:14px}
.error{display:block;color:#d34b4b;margin-top:16px;font-size:13px}
</style>
