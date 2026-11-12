// 只读诊断：视频码率审计 —— 量化「降码率能省多少空间」
// 用法：node deploy/diag-video-bitrate.cjs [抽样数，默认 40]
//
// 设计说明（踩过的坑）：
//   - 不要在远程用 `while read ... done < file` 循环调 ffprobe：ffprobe 会抢 stdin 导致挂死。
//   - ★ `xargs ... </dev/null` 是错的：xargs 默认从 stdin 读条目，加了 </dev/null 等于读空，
//     结果是「一条都不跑、静默无输出」。/dev/null 必须给 **ffprobe 自己**。
//   - ★ 不要试图在 JS 里拼 `xargs ... sh -c '...'` 的引号，嵌套必炸。
//     正确做法：在服务器上落一个 /tmp 小脚本，xargs 直接调它。
//   - ffprobe 的 csv 输出是**两行**（stream 一行、format 一行），并行时会交错。
//     用 `tr '\n' ','` 压成一行再 echo，保证一文件一行。
//   - 不要在远程写复杂 awk。只回传原始 CSV，统计在本地用 JS 算。
const { Client } = require('ssh2')

const SAMPLE = process.argv[2] || '40'

const CMD = `
DIR=/data/shortmax-uploads/videos
SAMPLE=${SAMPLE}
TOTAL=$(find $DIR -type f -name "*.mp4" | wc -l)

cat > /tmp/_vprobe.sh <<'SH'
#!/bin/sh
ffprobe -v error -select_streams v:0 \\
  -show_entries stream=codec_name,width,height,bit_rate \\
  -show_entries format=duration,size \\
  -of csv=p=0 "$1" </dev/null 2>/dev/null | tr '\\n' ','
echo
SH
chmod +x /tmp/_vprobe.sh

echo "###TOTAL###"; echo $TOTAL
echo "###DU###";    du -sb $DIR | cut -f1
echo "###CSV###"
STEP=$(( TOTAL / SAMPLE )); [ "$STEP" -lt 1 ] && STEP=1
find $DIR -type f -name "*.mp4" \\
  | awk -v s=$STEP -v n=$SAMPLE 'NR % s == 0 && c < n {print; c++}' \\
  | xargs -r -n1 -P 8 /tmp/_vprobe.sh
echo "###END###"
`

const conn = new Client()
let buf = ''
conn
  .on('ready', () => {
    conn.exec(CMD, (err, stream) => {
      if (err) throw err
      stream.on('data', (d) => (buf += d.toString()))
      stream.stderr.on('data', () => {})
      stream.on('close', () => {
        conn.end()
        report(buf)
      })
    })
  })
  .on('error', (e) => {
    console.error('SSH 错误:', e.message)
    process.exitCode = 1
  })
  .connect({
    host: '206.187.222.44',
    username: 'root',
    password: 'Aa6991573',
    readyTimeout: 30000,
    keepaliveInterval: 10000,
  })

function report(raw) {
  const total = (raw.match(/###TOTAL###\n(\d+)/) || [])[1]
  const duBytes = (raw.match(/###DU###\n(\d+)/) || [])[1]
  const csvPart = raw.split('###CSV###')[1] || ''
  const lines = csvPart.split('###END###')[0].trim().split('\n').filter(Boolean)

  const rows = []
  for (const ln of lines) {
    const p = ln.trim().replace(/,$/, '').split(',')
    // 形如：h264,1080,1922,3410654,110.922993,49171130
    if (p.length < 6) continue
    const codec = p[0], w = +p[1], h = +p[2], vbr = +p[3], dur = +p[4], size = +p[5]
    if (!dur || !size) continue
    rows.push({ w, h, vbr, codec, dur, size })
  }

  console.log('='.repeat(62))
  console.log('视频码率审计（只读抽样）')
  console.log('='.repeat(62))
  console.log(`  mp4 文件数 : ${total}`)
  console.log(`  目录体积   : ${(duBytes / 1073741824).toFixed(1)} GB`)
  console.log(`  抽样成功   : ${rows.length} 个`)
  if (!rows.length) {
    console.log('\n  ⚠️ 抽样失败，未取到 ffprobe 数据')
    return
  }

  const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length
  const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)] }

  const totalSize = rows.reduce((s, r) => s + r.size, 0)
  const totalDur = rows.reduce((s, r) => s + r.dur, 0)
  const avgSize = totalSize / rows.length
  const avgDur = totalDur / rows.length
  const origBr = (totalSize * 8) / totalDur

  console.log('\n--- 分辨率分布 ---')
  const res = {}
  rows.forEach((r) => (res[`${r.w}x${r.h}`] = (res[`${r.w}x${r.h}`] || 0) + 1))
  Object.entries(res).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => console.log(`  ${k.padEnd(14)} ${v} 个`))

  console.log('\n--- 编码分布 ---')
  const cod = {}
  rows.forEach((r) => (cod[r.codec] = (cod[r.codec] || 0) + 1))
  Object.entries(cod).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => console.log(`  ${k.padEnd(14)} ${v} 个`))

  console.log('\n--- 视频码率（Mbps）---')
  const brs = rows.filter((r) => r.vbr > 0).map((r) => r.vbr / 1e6)
  if (brs.length) {
    console.log(`  最小 ${Math.min(...brs).toFixed(2)}  中位 ${med(brs).toFixed(2)}  最大 ${Math.max(...brs).toFixed(2)}  均值 ${avg(brs).toFixed(2)}`)
  }
  console.log(`  （按文件大小/时长算的整体码率：${(origBr / 1e6).toFixed(2)} Mbps，含音频）`)

  console.log('\n--- 时长 / 大小 ---')
  console.log(`  时长  最短 ${Math.min(...rows.map((r) => r.dur)).toFixed(0)}s  中位 ${med(rows.map((r) => r.dur)).toFixed(0)}s  最长 ${Math.max(...rows.map((r) => r.dur)).toFixed(0)}s  均值 ${avgDur.toFixed(0)}s`)
  console.log(`  大小  平均 ${(avgSize / 1048576).toFixed(1)} MB`)

  const REAL_TOTAL_GB = 662.6
  const targets = [
    ['1080p 高码率', 2.5],
    ['720p 标准', 2.0],
    ['720p 经济', 1.2],
    ['480p 省流', 0.8],
    ['360p 极省', 0.5],
  ]

  console.log('\n--- ★ 降码率收益测算（按码率线性缩放，含 128kbps 音频）---')
  console.log('  ' + '档位'.padEnd(16) + '目标码率'.padEnd(12) + '预计总体积'.padEnd(14) + '可释放')
  console.log('  ' + '-'.repeat(56))
  for (const [name, mbps] of targets) {
    const ratio = (mbps * 1e6 + 128000) / origBr
    const est = REAL_TOTAL_GB * ratio
    const freed = REAL_TOTAL_GB * (1 - ratio)
    console.log(
      '  ' + name.padEnd(16) + (mbps + ' Mbps').padEnd(12) + (est.toFixed(0) + ' GB').padEnd(14) +
      `${freed.toFixed(0)} GB  (${((1 - ratio) * 100).toFixed(0)}%)`
    )
  }

  console.log('\n--- 转码工作量预估 ---')
  const totalDurHours = (avgDur * +total) / 3600
  console.log(`  素材总量约 ${totalDurHours.toFixed(0)} 小时`)
  console.log('  16 vCPU + x264 veryfast（1080p 约 3~5 倍速）')
  console.log(`  理论并行 ≈ ${(totalDurHours / (16 * 4)).toFixed(1)} 小时，留余量按 ${(totalDurHours / (16 * 2)).toFixed(0)}~${(totalDurHours / (16 * 1.5)).toFixed(0)} 小时估`)
  console.log('  本机磁盘实测 948 MB/s（oflag=direct），I/O 不是瓶颈')
  console.log('='.repeat(62))
}
