import {reactive} from 'vue'
import {can,adminHeaders} from './access'
export const chatAlerts=reactive({unread:0,sound:false,popup:null as null|{userId:string;name:string;text:string},targetUserId:''})
let audio:AudioContext|undefined
let previous=new Map<string,string>()
let busy=false
export async function enableChatSound(){
  try{audio ||= new ((window as any).AudioContext||(window as any).webkitAudioContext)();await audio!.resume();chatAlerts.sound=audio!.state==='running';if(chatAlerts.sound)beep()}catch{uni.showToast({title:'请允许浏览器播放声音',icon:'none'})}
}
function beep(){if(!audio||audio.state!=='running'||!chatAlerts.sound)return;const o=audio.createOscillator(),g=audio.createGain();o.connect(g);g.connect(audio.destination);o.frequency.value=880;g.gain.setValueAtTime(.12,audio.currentTime);g.gain.exponentialRampToValueAtTime(.001,audio.currentTime+.45);o.start();o.stop(audio.currentTime+.45)}
export async function pollChatAlerts(){
  if(busy)return
  if(!can('admin.chat.read')){chatAlerts.unread=0;chatAlerts.popup=null;previous.clear();return}
  busy=true
  try{const r=await fetch('/api/admin/chats',{headers:adminHeaders(),cache:'no-store'});if(!r.ok)return;const d=await r.json();const rows=d.conversations||[];chatAlerts.unread=rows.reduce((s:number,x:any)=>s+Number(x.unread||0),0);let fresh=false;const next=new Map<string,string>();for(const x of rows){const key=JSON.stringify([x.updatedAt,x.lastMessage,x.unread]);next.set(x.userId,key);if(x.unread>0&&previous.get(x.userId)!==key){fresh=true;chatAlerts.popup={userId:x.userId,name:x.nickname||x.username||'用户',text:x.lastMessage||'发来一条新消息'}}}previous=next;if(fresh)beep()}catch{}finally{busy=false}
}
