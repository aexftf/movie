const fs = require('fs')
const path = require('path')
const { spawn } = require('child_process')
const roots = process.argv.includes('--batch6') ? ['output/upload-staging6'] : process.argv.includes('--batch5') ? ['output/upload-staging5'] : process.argv.includes('--batch4') ? ['output/upload-staging4'] : process.argv.includes('--new') ? ['output/upload-staging3'] : ['output/upload-staging', 'output/upload-staging2', 'output/upload-staging3']
const outRoot = process.argv.includes('--batch6') ? 'output/h264-batch6' : process.argv.includes('--batch5') ? 'output/h264-batch5' : process.argv.includes('--batch4') ? 'output/h264-batch4' : process.argv.includes('--new') ? 'output/h264-new' : 'output/h264'
const files = roots.flatMap(root => fs.existsSync(root) ? walk(root) : [])
let next = 0, done = 0, failed = 0
const concurrencyArg = process.argv.find(a => /^\d+$/.test(a))
const concurrency = Math.min(8, Math.max(2, Number(concurrencyArg || 6)))
function walk(dir) { return fs.readdirSync(dir, { withFileTypes: true }).flatMap(e => { const p = path.join(dir, e.name); return e.isDirectory() ? walk(p) : e.name.toLowerCase().endsWith('.mp4') ? [p] : [] }) }
function outputFor(input) { return path.join(outRoot, path.basename(path.dirname(input)), path.basename(input)) }
function transcode(input) { return new Promise((resolve, reject) => { const out = outputFor(input); fs.mkdirSync(path.dirname(out), { recursive: true }); if (fs.existsSync(out) && fs.statSync(out).size > 10000) return resolve(); const p = spawn('ffmpeg.exe', ['-y','-hide_banner','-loglevel','error','-i',input,'-c:v','libx264','-preset','ultrafast','-crf','27','-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-movflags','+faststart',out], { stdio: ['ignore','ignore','pipe'] }); let err=''; p.stderr.on('data', d => err += d); p.on('close', code => code===0 ? resolve() : reject(new Error(err.slice(-500)))) }) }
async function worker() { while (true) { const i = next++; if (i >= files.length) return; try { await transcode(files[i]); done++ } catch (e) { failed++; console.error(`FAILED ${files[i]} ${e.message}`) } if ((done + failed) % 10 === 0) console.log(`PROGRESS ${done+failed}/${files.length} ok=${done} failed=${failed}`) } }
Promise.all(Array.from({ length: concurrency }, worker)).then(() => { console.log(`DONE total=${files.length} ok=${done} failed=${failed}`); process.exit(failed ? 1 : 0) })
