<template>
  <AdminLayout active="chat" title="客服会话">
    <view class="page-head"><view><h1>客服会话</h1><p>接收并回复 App 用户消息 · 北京时间</p></view><view><button @click="chatAlerts.sound ? chatAlerts.sound=false : enableChatSound()">{{chatAlerts.sound?'提示音已开启（点击关闭）':'开启新消息提示音'}}</button><b v-if="chatAlerts.unread" style="display:block;color:#d83b36;margin-top:12px">❗ {{chatAlerts.unread}} 条未读消息，请及时查看</b></view></view>
    <view class="chat-panel">
      <aside class="conversation-list"><view class="list-title"><b>全部会话</b><span>{{ conversations.length }}</span></view><view v-if="!conversations.length" class="empty-list">暂无用户咨询</view><view v-for="item in conversations" :key="item.userId" class="conversation" :class="{active:selectedId===item.userId}" @click="selectConversation(item)"><view class="avatar">{{ item.nickname.slice(0,1) }}</view><view class="summary"><view><b>{{ item.nickname }}</b><time>{{ shortTime(item.updatedAt) }}</time></view><text>{{ chatPreview(item.lastMessage) }}</text><small>{{ item.phone||item.username }}</small></view><em v-if="item.unread">{{ item.unread }}</em></view></aside>
      <section class="message-area">
        <template v-if="selected"><header><view class="avatar">{{ selected.nickname.slice(0,1) }}</view><view><b>{{ selected.nickname }}</b><small>{{ selected.phone }} · {{ selected.username }}</small></view><button v-if="can('admin.chat.delete')" class="delete-chat" @click="confirmDelete"><AppIcon name="trash" :size="28"/>删除记录</button></header><scroll-view class="message-list" scroll-y :scroll-into-view="lastMessageId" scroll-with-animation><view v-for="message in messages" :id="`admin-message-${message.id}`" :key="message.id" class="message" :class="message.role"><view class="bubble"><image v-if="chatImage(message.text)" class="chat-image" :src="chatImage(message.text)" mode="widthFix" @click="previewChatImage(message.text)"/><text v-else>{{ message.text }}</text><view class="meta"><small>{{ chatTime(message.createdAt) }}</small><em v-if="message.auto" class="auto-badge">自动</em></view></view></view><view class="bottom-space"/></scroll-view><footer v-if="can('admin.chat.reply')"><view class="image-button" :class="{busy:sending}" @click="chooseChatImage"><text class="glyph">▧</text><small>图片</small></view><textarea v-model="draft" maxlength="1000" placeholder="请输入回复内容" :show-confirm-bar="false"/><view class="reply-actions"><small>{{draft.length}} / 1000</small><button :disabled="sending||!draft.trim()" @click="reply">{{ sending?'发送中':'发送回复' }}</button></view></footer></template>
        <view v-else class="empty-chat"><view>◇</view><b>选择一个用户会话</b><text>用户从 App 发来消息后会显示在左侧</text></view>
      </section>
    </view>
  </AdminLayout>
</template>
<script setup lang="ts">
import {chatImage,previewChatImage,chatPreview} from '../../utils/chatImage'
import {chatTime} from '../../utils/chatTime'
import {can,adminHeaders} from '../../utils/access'
import {chatAlerts,enableChatSound,pollChatAlerts} from '../../utils/chatAlerts'
import {computed,ref} from 'vue'
import {onHide,onShow,onUnload} from '@dcloudio/uni-app'
import AdminLayout from '../../components/AdminLayout.vue'
import AppIcon from '../../components/AppIcon.vue'
type Conversation={userId:string;nickname:string;username:string;phone:string;lastMessage:string;updatedAt:string;unread:number}
type Message={id:string;role:'user'|'agent';text:string;createdAt:string;auto?:boolean}
const conversations=ref<Conversation[]>([]),selectedId=ref(''),messages=ref<Message[]>([]),draft=ref(''),sending=ref(false)
const selected=computed(()=>conversations.value.find(item=>item.userId===selectedId.value));const lastMessageId=computed(()=>messages.value.length?`admin-message-${messages.value[messages.value.length-1].id}`:'')
let timer:any
function shortTime(value:string){return chatTime(value).slice(5,16)}
async function loadConversations(){if(!can('admin.chat.read'))return;try{const response=await fetch('/api/admin/chats',{cache:'no-store'});const data=await response.json();if(response.ok){conversations.value=data.conversations||[];if(selectedId.value&&!conversations.value.some(item=>item.userId===selectedId.value))selectedId.value='';}}catch{}}
async function loadMessages(){if(!selectedId.value)return;try{const response=await fetch(`/api/admin/chats/${encodeURIComponent(selectedId.value)}`,{cache:'no-store'});const data=await response.json();if(response.ok)messages.value=data.messages||[]}catch{}}
async function selectConversation(item:Conversation){selectedId.value=item.userId;await loadMessages();await loadConversations();await pollChatAlerts()}
async function reply(){const text=draft.value.trim();if(!text||!selectedId.value||sending.value)return;sending.value=true;try{const response=await fetch('/api/admin/chat/reply',{method:'POST',headers:{'Content-Type':'application/json',...adminHeaders()},body:JSON.stringify({userId:selectedId.value,text})});const data=await response.json();if(!response.ok)throw new Error(data.error||'发送失败');draft.value='';await Promise.all([loadMessages(),loadConversations()])}catch(e:any){uni.showToast({title:e.message||'发送失败',icon:'none'})}finally{sending.value=false}}
// 后台客服回复图片：先传图拿到 /uploads/images/chat-<32hex>.<ext>，
// 再用同样的 [图片]<url> 文本发出去 —— 用户端 chatImage() 会把它渲染成图片，
// 所以服务端回复接口和两端渲染层都不用改。
function chooseChatImage(){
  if(sending.value||!selectedId.value)return
  const input=document.createElement('input');input.type='file';input.accept='image/png,image/jpeg';input.style.display='none';document.body.appendChild(input)
  input.onchange=()=>{const file=input.files?.[0];input.remove();if(file)void uploadChatImage(file)}
  input.oncancel=()=>input.remove()
  input.click()
}
async function uploadChatImage(file:File){
  if(!['image/png','image/jpeg'].includes(file.type)||file.size>5*1024*1024){uni.showToast({title:'请选择5MB以内JPG/PNG图片',icon:'none'});return}
  const userId=selectedId.value
  if(!userId||sending.value)return
  sending.value=true
  try{
    const form=new FormData();form.append('file',file,file.name)
    const uploaded=await fetch('/api/access/admin-chat-image',{method:'POST',headers:{...adminHeaders()},body:form})
    const info=await uploaded.json().catch(()=>({}))
    if(!uploaded.ok||!info.url)throw new Error(info.error||'图片上传失败')
    const sent=await fetch('/api/admin/chat/reply',{method:'POST',headers:{'Content-Type':'application/json',...adminHeaders()},body:JSON.stringify({userId,text:'[图片]'+info.url})})
    if(!sent.ok)throw new Error('图片已上传，但消息发送失败，请重试')
    await Promise.all([loadMessages(),loadConversations()])
  }catch(e:any){uni.showToast({title:e.message||'图片发送失败',icon:'none'})}finally{sending.value=false}
}
function confirmDelete(){if(!selected.value)return;uni.showModal({title:'删除聊天记录',content:`确定删除与“${selected.value.nickname}”的全部聊天记录吗？用户账号不会被删除。`,confirmText:'确认删除',confirmColor:'#d14f48',success:result=>{if(result.confirm)void deleteConversation()}})}
async function deleteConversation(){const userId=selectedId.value;if(!userId)return;try{const response=await fetch(`/api/admin/chats/${encodeURIComponent(userId)}`,{method:'DELETE'});const data=await response.json();if(!response.ok)throw new Error(data.error||'删除失败');selectedId.value='';messages.value=[];draft.value='';await loadConversations();await loadMessages();uni.showToast({title:'聊天记录已删除',icon:'success'})}catch(e:any){uni.showToast({title:e.message||'删除失败',icon:'none'})}}
async function refresh(){await pollChatAlerts();await loadConversations();if(chatAlerts.targetUserId){selectedId.value=chatAlerts.targetUserId;chatAlerts.targetUserId='';}if(typeof document==='undefined'||document.visibilityState==='visible')await loadMessages()}
onShow(()=>{void refresh();clearInterval(timer);timer=setInterval(()=>void refresh(),3000)});onHide(()=>clearInterval(timer));onUnload(()=>clearInterval(timer))
</script>
<style scoped lang="scss">
.page-head{display:flex;align-items:flex-end;justify-content:space-between;margin-bottom:24px}.page-head h1{margin:0;color:#182233;font-size:28px}.page-head p{margin:7px 0 0;color:#8b95a5;font-size:13px}.online{display:flex;align-items:center;gap:8px;color:#39765b;font-size:12px}.online i{width:8px;height:8px;border-radius:50%;background:#32bd74;box-shadow:0 0 0 4px rgba(50,189,116,.12)}.chat-panel{height:calc(100vh - 180px);min-height:560px;display:grid;grid-template-columns:330px minmax(0,1fr);overflow:hidden;border:1px solid #e3e8ef;border-radius:8px;background:#fff;box-shadow:0 12px 35px rgba(29,42,62,.06)}.conversation-list{overflow-y:auto;border-right:1px solid #e8ecf1;background:#fbfcfd}.list-title{height:62px;padding:0 18px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #e8ecf1}.list-title b{font-size:15px;color:#273244}.list-title span{min-width:24px;padding:3px 7px;text-align:center;border-radius:12px;color:#8a6409;background:#fff3ce;font-size:11px}.conversation{position:relative;min-height:92px;padding:16px;display:flex;gap:12px;border-bottom:1px solid #edf0f4;cursor:pointer}.conversation:hover,.conversation.active{background:#fff8e7}.avatar{width:42px;height:42px;flex:none;display:flex;align-items:center;justify-content:center;border-radius:50%;color:#604200;background:linear-gradient(145deg,#f4d06c,#d49b26);font-size:15px;font-weight:700}.summary{flex:1;min-width:0}.summary>view{display:flex;justify-content:space-between;gap:8px}.summary b{color:#2b3648;font-size:13px}.summary time{color:#a0a8b5;font-size:10px}.summary text,.summary small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.summary text{margin-top:8px;color:#657184;font-size:12px}.summary small{margin-top:5px;color:#a0a8b5;font-size:10px}.conversation em{position:absolute;right:14px;bottom:14px;min-width:18px;height:18px;padding:0 5px;border-radius:9px;text-align:center;line-height:18px;color:#fff;background:#e0574f;font-size:10px;font-style:normal}.empty-list{padding:70px 15px;text-align:center;color:#a0a8b5;font-size:12px}.message-area{min-width:0;display:flex;flex-direction:column;background:#f6f8fa}.message-area header{height:70px;padding:0 22px;display:flex;align-items:center;gap:12px;border-bottom:1px solid #e4e8ed;background:#fff}.message-area header b,.message-area header small{display:block}.message-area header b{color:#263244;font-size:14px}.message-area header small{margin-top:5px;color:#96a0af;font-size:11px}.delete-chat{margin-left:auto;height:34px;padding:0 11px;display:flex;align-items:center;gap:6px;border:1px solid #efcfcc;border-radius:6px;color:#bd4d47;background:#fff7f6;font-size:12px}.delete-chat:hover{border-color:#d96861;background:#fff1ef}.message-list{flex:1;height:0;padding:20px 25px}.message{display:flex;margin:13px 0}.message.agent{justify-content:flex-end}.bubble{max-width:68%;padding:12px 15px;border:1px solid #e2e7ed;border-radius:5px 14px 14px;background:#fff;color:#364152}.agent .bubble{border:0;border-radius:14px 5px 14px 14px;background:#eac04d;color:#302100}.bubble text,.bubble small{display:block}.bubble text{font-size:13px;line-height:1.6;word-break:break-word}.bubble small{margin-top:6px;color:#929bab;font-size:10px}.agent .bubble small{color:#826315;text-align:right}.bottom-space{height:20px}.message-area footer{min-height:112px;padding:13px 16px;display:flex;gap:12px;border-top:1px solid #e2e7ed;background:#fff}.message-area footer textarea{position:relative;z-index:2;flex:1;width:auto;height:78px;padding:11px 13px;border:1px solid #d8dee7;border-radius:7px;outline:0;resize:none;color:#344054;background:#fafbfc;font-size:14px;line-height:1.5}.message-area footer textarea:focus{border-color:#d7aa35;background:#fff;box-shadow:0 0 0 3px rgba(215,170,53,.12)}.reply-actions{width:110px;display:flex;flex-direction:column;align-items:stretch;justify-content:flex-end;gap:8px}.reply-actions small{text-align:center;color:#9aa4b2;font-size:10px}.message-area footer button{width:110px;height:46px;border-radius:7px;color:#2e2000;background:#ddb03b;font-size:13px}.message-area footer button[disabled]{opacity:.5}.empty-chat{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#9ba5b3}.empty-chat view{font-size:54px;color:#d2a932}.empty-chat b{margin-top:14px;color:#536174;font-size:15px}.empty-chat text{margin-top:8px;font-size:12px}@media(max-width:800px){.chat-panel{grid-template-columns:1fr;height:auto}.conversation-list{max-height:300px;border-right:0}.message-area{min-height:540px}.page-head{align-items:flex-start}.message-area footer{position:sticky;bottom:0}.delete-chat{padding:0 9px}.delete-chat .app-icon{display:none}}
</style>
<style scoped lang="scss">
.message-area{height:100%;min-height:0;display:grid;grid-template-rows:70px minmax(0,1fr) 112px;overflow:hidden}
.message-area header{height:auto;min-height:0}
.message-area .message-list{width:100%;height:100%;min-height:0;overflow:hidden}
.message-area footer{height:112px;min-height:0}
@media(max-width:800px){.message-area{height:540px;min-height:540px;grid-template-rows:70px minmax(0,1fr) 112px}}
</style>
<style scoped>.chat-image{width:220px;max-width:100%;border-radius:8px;cursor:pointer}.composer input{min-width:0}
.meta{display:flex;align-items:center;gap:8px;margin-top:6px}.meta small{margin-top:0}
.agent .meta{justify-content:flex-end}
.auto-badge{font-style:normal;font-size:10px;line-height:1;padding:3px 6px;border-radius:5px;background:rgba(0,0,0,.09);color:#6d5a1c}
.message.agent .auto-badge{background:rgba(0,0,0,.14);color:#6b5210}
/* 后台回复图片按钮。用 view 而不是 button —— footer 里已有
   `.message-area footer button{width:110px;height:46px}` 会串味。 */
.message-area footer .image-button{width:74px;height:78px;flex:none;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;border:1px solid #d8dee7;border-radius:7px;background:#fafbfc;color:#5d6b7f;cursor:pointer;user-select:none;transition:border-color .15s,color .15s,background .15s}
.message-area footer .image-button:hover{border-color:#d7aa35;color:#8a6409;background:#fffdf6}
.message-area footer .image-button.busy{opacity:.5;cursor:not-allowed}
.message-area footer .image-button .glyph{font-size:22px;line-height:1}
.message-area footer .image-button small{font-size:11px;line-height:1;color:inherit}
</style>
