<template><view class="role-control" v-if="can('admin.users.roles')"><button @click="open">分配 APP 角色</button><view v-if="visible" class="mask" @click.self="visible=false"><view class="dialog"><h2>{{name}}的 APP 角色</h2><p class="hint">选择一个或多个角色，保存后立即限制 APP 操作。会员等级和余额不会改变。</p><view v-if="error" class="error">{{error}}</view><checkbox-group class="role-options" @change="selected=$event.detail.value"><label v-for="r in roles" :key="r.id"><checkbox :value="r.id" :checked="selected.includes(r.id)"/>{{r.name}} <small>{{r.enabled?'':'（已停用）'}}</small></label></checkbox-group><view class="dialog-actions"><button @click="visible=false">取消</button><button class="primary" :disabled="busy||!selected.length" @click="save">保存分配</button></view></view></view></view></template>
<script setup lang="ts">
import {ref} from 'vue'
import {can,accessRequest} from '../utils/access'
const props=defineProps<{id:string;name:string;roleIds:string[]}>(),emit=defineEmits(['saved'])
const visible=ref(false),roles=ref<any[]>([]),selected=ref<string[]>([]),error=ref(''),busy=ref(false)
async function open(){visible.value=true;selected.value=[...props.roleIds];error.value='';try{roles.value=(await accessRequest('roles')).roles.filter((r:any)=>r.scope==='app')}catch(e:any){error.value=e.message}}
async function save(){busy.value=true;try{await accessRequest('users/assign',{id:props.id,roleIds:selected.value});visible.value=false;emit('saved');uni.showToast({title:'角色已分配'})}catch(e:any){error.value=e.message}finally{busy.value=false}}
</script>
<style scoped lang="scss">@import '../styles/access-admin.scss';.role-control>button{background:#f0f4fb;color:#527197;font-size:11px;border-radius:5px;padding:5px 9px;white-space:nowrap}</style>
