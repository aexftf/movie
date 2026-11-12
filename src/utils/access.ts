import { reactive } from 'vue'

export const access = reactive({ token: String(uni.getStorageSync('shortmax:admin:token') || ''), staff: null as any, ready: false, appPermissions: [] as string[] })
export const adminPages: Record<string,string> = {admin:'admin.dashboard',content:'admin.content.read',audit:'admin.content.read',users:'admin.users.read',staff:'admin.staff',permissions:'admin.roles',withdrawals:'admin.withdraw.read',chat:'admin.chat.read',autoreply:'admin.config',announcements:'admin.config',contact:'admin.config',help:'admin.help'}
export const appPages: Record<string,string> = {index:'app.browse',player:'app.watch',theater:'app.browse',vip:'app.member',recharge:'app.member',earnings:'app.wallet',records:'app.wallet',withdraw:'app.withdraw',invite:'app.invite',chat:'app.chat',service:'app.chat',settings:'app.settings',notifications:'app.notifications'}
export function can(permission:string) { return Boolean(access.staff?.permissions?.includes(permission)) }
export function adminHeaders() { return access.token ? {'X-Admin-Token':access.token} : {} }
export async function accessRequest(path:string, body?:unknown) {
  const response=await fetch('/api/access/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json',...adminHeaders()},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'})
  const data=await response.json();if(!response.ok)throw new Error(data.error||'操作失败');return data
}
export async function refreshAdmin() {
  if(!access.token){access.ready=true;return}
  try{access.staff=(await accessRequest('me')).staff}catch{access.staff=null;access.token='';uni.removeStorageSync('shortmax:admin:token')}finally{access.ready=true}
}
export async function loginAdmin(username:string,password:string) {
  const data=await accessRequest('login',{username,password});access.token=data.token;access.staff=data.staff;access.ready=true;uni.setStorageSync('shortmax:admin:token',data.token)
}
export async function logoutAdmin(){try{await accessRequest('logout',{})}finally{access.token='';access.staff=null;uni.removeStorageSync('shortmax:admin:token');uni.removeStorageSync('shortmax:admin:auth')}}
export function appToken(){return String((uni.getStorageSync('shortmax:user:v3')||{}).token||'')}
// 安全解析响应体：空 body（CDN 521 / 网关错误页）或非 JSON 时不抛原始 SyntaxError
async function readJsonSafe(response:Response):Promise<any>{
  const text=await response.text().catch(()=> '')
  if(!text)return null
  try{return JSON.parse(text)}catch{return null}
}
export async function allowApp(permission:string, token=appToken(), notify=true){
  if(!token){if(notify)uni.showToast({title:'请先登录账号',icon:'none'});return false}
  for(let attempt=0;attempt<2;attempt++){
    try{
      const response=await fetch('/api/access/action',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({permission})})
      const data=await readJsonSafe(response)
      // 拿不到 JSON = 链路/网关层故障（如 CDN 521 空响应）：重试一次，不打扰用户
      if(!data){
        if(attempt===0){await new Promise(r=>setTimeout(r,300));continue}
        if(notify)uni.showToast({title:response.status===401?'登录已过期，请重新登录':'网络繁忙，请稍后重试',icon:'none'})
        return false
      }
      if(!response.ok){if(notify)uni.showToast({title:String(data.error||'暂无操作权限'),icon:'none'});return false}
      access.appPermissions=Array.isArray(data.permissions)?data.permissions:[]
      return true
    }catch{
      // 纯网络异常（断网 / 连接被重置）同样重试一次
      if(attempt===0){await new Promise(r=>setTimeout(r,300));continue}
      if(notify)uni.showToast({title:'网络繁忙，请稍后重试',icon:'none'})
      return false
    }
  }
  return false
}
export function installAccessTransport(){
  if(typeof window==='undefined')return
  const original=window.fetch.bind(window)
  window.fetch=(input,init={})=>{
    const url=new URL(typeof input==='string'?input:input instanceof URL?input.href:input.url,window.location.href)
    if(url.origin===window.location.origin&&url.pathname.startsWith('/api/')){
      const headers=new Headers(input instanceof Request?input.headers:undefined);new Headers(init.headers).forEach((v,k)=>headers.set(k,v))
      const admin=window.location.hash.includes('/pages/admin/')
      if(admin&&access.token)headers.set('X-Admin-Token',access.token)
      if(!admin&&!headers.has('Authorization')&&appToken())headers.set('Authorization',`Bearer ${appToken()}`)
      init={...init,headers}
    }
    return original(input,init)
  }
}
