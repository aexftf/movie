const fs=require('fs'),path=require('path');
const base='http://206.187.222.44', id='D1788795786735';
const folder='output/upload-staging4/霸王龙窝来了个小姐姐';
const log='output/restored-series-map.json';
async function main(){
 const state=await(await fetch(base+'/api/drama-state')).json();
 const drama=state.dramas.find(d=>d.id===id);if(!drama)throw Error('Missing catalog entry');
 const map=fs.existsSync(log)?JSON.parse(fs.readFileSync(log)):[];
 for(const ep of drama.episodes){
  if(map.some(r=>r.original===ep.url))continue;
  const f=fs.readdirSync(folder).find(f=>f.endsWith('_第'+String(ep.id).padStart(2,'0')+'集.mp4'));
  if(!f)throw Error('Local episode absent: '+ep.id);
  const body=new FormData();body.append('type','video');body.append('file',new Blob([fs.readFileSync(path.join(folder,f))]),'restore-'+ep.id+'.mp4');
  const r=await fetch(base+'/api/upload',{method:'POST',body,signal:AbortSignal.timeout(3600000)});const d=await r.json();if(!r.ok||!d.url)throw Error(JSON.stringify(d));
  map.push({original:ep.url,recovered:d.url});fs.writeFileSync(log,JSON.stringify(map,null,2));console.log('Recovered',ep.id,'/',drama.episodes.length);
 }
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
