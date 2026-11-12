const fs=require('fs'),path=require('path'),{spawnSync}=require('child_process');
const seven='C:/Program Files/NVIDIA Corporation/NVIDIA GeForce Experience/7z.exe';const srcDir='D:/微信记录/xwechat_files/wxid_dgkpr0dm2zcl22_b86e/msg/file/2026-09';
const names=['末世重生我疯狂囤物资逆袭大佬.zip','霸王龙窝来了个小姐姐.zip','听懂兽语，我渔场成了海洋馆(1).zip','明明你们都是诡异，怎么都怕我.zip','神话祭坛.zip','邪神墨然.zip','咸鱼老公藏不住了.zip','姚之基石第二季.zip'];const out='output/upload-staging4';fs.mkdirSync(out,{recursive:true});
for(const n of names){const f=path.join(srcDir,n),d=path.join(out,path.basename(n,path.extname(n)));fs.mkdirSync(d,{recursive:true});console.log('EXTRACT',n);const r=spawnSync(seven,['x','-y',f,`-o${d}`],{stdio:'inherit'});if(r.status!==0)process.exit(r.status||1)}
console.log('VIDEOS',walk(out).length);function walk(d){return fs.readdirSync(d,{withFileTypes:true}).flatMap(e=>{const p=path.join(d,e.name);return e.isDirectory()?walk(p):e.name.toLowerCase().endsWith('.mp4')?[p]:[]})}
