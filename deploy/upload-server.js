const express = require('express')
const multer = require('multer')
const fs = require('fs')
const path = require('path')
const app = express()
// Keep uploaded media on the same server and under the public Nginx media root.
// This path is shared with the H5 app so the URL returned below is immediately playable.
const root = '/var/www/shortmax/uploads'
const stateFile = '/var/lib/shortmax/drama-state.json'
fs.mkdirSync(path.join(root, 'images'), { recursive: true })
fs.mkdirSync(path.join(root, 'videos'), { recursive: true })
const storage = multer.diskStorage({ destination: (req, file, cb) => cb(null, path.join(root, req.body.type === 'video' ? 'videos' : 'images')), filename: (req, file, cb) => cb(null, `${Date.now()}-${file.originalname.replace(/[^a-zA-Z0-9._-]/g, '')}`) })
const upload = multer({ storage, limits: { fileSize: 5 * 1024 * 1024 * 1024 }, fileFilter: (req, file, cb) => cb(null, req.body.type === 'video' ? file.mimetype.startsWith('video/') : file.mimetype.startsWith('image/')) })
app.use(express.json({ limit: '10mb' }))
app.post('/api/upload', upload.single('file'), (req, res) => { if (!req.file) return res.status(400).json({ error: 'invalid file' }); res.json({ url: `/uploads/${req.body.type === 'video' ? 'videos' : 'images'}/${req.file.filename}` }) })
app.post('/api/drama-delete', (req, res) => {
  const id = String(req.body?.id || '')
  if (!id) return res.status(400).json({ error: 'invalid drama id' })
  try {
    let state = { dramas: [], deletedIds: [] }
    try { state = JSON.parse(fs.readFileSync(stateFile, 'utf8')) } catch {}
    const drama = (state.dramas || []).find(item => item.id === id)
    const urls = drama ? [drama.cover, ...(drama.episodes || []).map(item => item.url)] : []
    for (const url of urls) {
      const match = typeof url === 'string' && url.match(/^\/uploads\/(videos|images)\/([^/]+)$/)
      if (!match) continue
      const file = path.join(root, match[1], match[2])
      if (file.startsWith(path.join(root, match[1]) + path.sep)) { try { fs.unlinkSync(file) } catch (error) { if (error.code !== 'ENOENT') throw error } }
    }
    state.dramas = (state.dramas || []).filter(item => item.id !== id)
    state.deletedIds = Array.from(new Set([...(state.deletedIds || []), id]))
    const temp = `${stateFile}.tmp`
    fs.writeFileSync(temp, JSON.stringify(state), 'utf8')
    fs.renameSync(temp, stateFile)
    res.json({ ok: true, removed: Boolean(drama) })
  } catch (error) { res.status(500).json({ error: error.message }) }
})
app.listen(3100, '127.0.0.1', () => console.log('shortmax upload service listening on 127.0.0.1:3100'))
