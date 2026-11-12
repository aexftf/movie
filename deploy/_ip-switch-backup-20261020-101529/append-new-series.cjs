const fs=require('fs'),path=require('path');
const csv=fs.readFileSync('output/upload-results-20260906-new.csv','utf8');
const rows=[]; for(const line of csv.split(/\r?\n/)){const m=line.match(/^"([^"]+\.mp4)",000,"\{\\"url\\":\\"([^"\\]+)\}/);if(m)rows.push({file:m[1].replace(/\\/g,'/'),url:m[2]})}
const groups=new Map(); for(const r of rows){const parts=r.file.split('/');const series=parts[parts.length-2];const name=path.basename(r.file,'.mp4');const ep=Number((name.match(/第(\d+)集/)||[])[1])||0;if(!ep)continue;if(!groups.has(series))groups.set(series,[]);groups.get(series).push({id:ep,title:`第${ep}集`,duration:'00:30',url:r.url})}
const cats={'沉睡十万年，我的宗门只剩三个弟子':'玄幻','幡来！第一季':'古装','被贬北凉的弃子，三年后十万铁骑兵临城下':'战神','极寒重生之我中了一千亿':'重生','镇北王！你欠我三年压岁包':'都市','镇北少帅':'战神'};
const block=[...groups.entries()].map(([title,eps])=>({id:'uploaded-'+title.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g,''),title,category:cats[title]||'都市',cover:'',episodes:eps.sort((a,b)=>a.id-b.id)}));
const p='src/utils/uploadedManifest.ts';let s=fs.readFileSync(p,'utf8');const marker='\n]\n';const at=s.lastIndexOf(marker);if(at<0)throw Error('marker');const json=JSON.stringify(block,null,2).replace(/^/gm,'  ');const ts=json.replace(/"/g,'"');s=s.slice(0,at)+',\n'+ts+s.slice(at);fs.writeFileSync(p,s);console.log('groups',block.map(x=>`${x.title}:${x.episodes.length}`).join(','),'rows',rows.length)
