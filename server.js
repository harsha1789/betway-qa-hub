// Betway Africa QA knowledge hub: web server with Gemini-powered AI features.
// Needs Node.js 18 or newer. No packages to install.
// The Gemini API key is read from the GEMINI_API_KEY setting (environment variable or .env file)
// and never sent to the browser.

const http = require('http');
const fs = require('fs');
const path = require('path');
const { Readable } = require('stream');

// ---- settings ----------------------------------------------------------
loadEnvFile(path.join(__dirname, '.env'));
const PORT = Number(process.env.PORT || 8080);
const KEY = (process.env.GEMINI_API_KEY || '').trim();
const MODEL = process.env.GEMINI_MODEL || 'gemini-3.8-flash';
const MODEL_QUICK = process.env.GEMINI_MODEL_QUICK || 'gemini-3.5-flash-lite';
// "auto": keys starting "AQ." are Vertex AI express-mode keys, others are Google AI Studio keys.
const BACKEND = (process.env.GEMINI_BACKEND || 'auto').toLowerCase();
const RATE = Number(process.env.AI_REQUESTS_PER_MINUTE || 20);      // per person (IP address)
const USER = process.env.HUB_USER || '';                            // optional sign-in
const PASS = process.env.HUB_PASSWORD || '';
const PUBLIC = path.join(__dirname, 'public');

const vertex = BACKEND === 'vertex' || (BACKEND === 'auto' && KEY.startsWith('AQ.'));
const endpoint = (model, stream) => vertex
  ? `https://aiplatform.googleapis.com/v1/publishers/google/models/${encodeURIComponent(model)}:${stream ? 'streamGenerateContent?alt=sse' : 'generateContent'}`
  : `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:${stream ? 'streamGenerateContent?alt=sse' : 'generateContent'}`;

const TYPES = { '.html': 'text/html; charset=utf-8', '.json': 'application/json', '.js': 'text/javascript', '.css': 'text/css', '.webp': 'image/webp', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon' };

// ---- server --------------------------------------------------------------
http.createServer(async (req, res) => {
  try {
    if (USER && !signedIn(req)) {
      res.writeHead(401, { 'WWW-Authenticate': 'Basic realm="Betway QA hub"' });
      return res.end('Sign-in required');
    }
    const url = new URL(req.url, 'http://x');
    if (url.pathname === '/api/status') return json(res, 200, { ai: !!KEY });
    if (url.pathname === '/api/ai') return await ai(req, res);
    if (req.method !== 'GET' && req.method !== 'HEAD') return json(res, 405, { error: 'Method not allowed' });
    return serveFile(url.pathname, res);
  } catch (e) {
    console.error(e);
    if (!res.headersSent) json(res, 500, { error: 'Server error' }); else res.end();
  }
}).listen(PORT, () => {
  console.log(`Betway QA hub running on http://localhost:${PORT}`);
  console.log(KEY ? `AI features on: ${vertex ? 'Vertex AI express mode' : 'Google AI Studio'}, model ${MODEL}` : 'AI features off: set GEMINI_API_KEY in .env to turn them on');
  if (USER) console.log('Sign-in required (HUB_USER / HUB_PASSWORD)');
});

// ---- AI requests ----------------------------------------------------------
const hits = new Map();
async function ai(req, res) {
  if (req.method !== 'POST') return json(res, 405, { error: 'Method not allowed' });
  if (!KEY) return json(res, 503, { error: 'AI is not set up on this server' });
  if (limited(req)) return json(res, 429, { error: 'Too many requests, try again in a minute' });

  let body;
  try { body = JSON.parse(await readBody(req, 12 * 1024 * 1024)); } catch { return json(res, 400, { error: 'Bad request' }); }
  const msgs = Array.isArray(body.messages) ? body.messages.slice(-12) : [];
  const images = Array.isArray(body.images) ? body.images.slice(0, 2) : [];
  const chars = msgs.reduce((a, m) => a + String(m && m.content || '').length, 0);
  if (!msgs.length || chars > 150000 || images.some(i => typeof i !== 'string' || i.length > 6e6)) return json(res, 400, { error: 'Request too large' });

  const contents = msgs.map(m => ({ role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: String(m.content || '') }] }));
  const last = contents[contents.length - 1];
  for (const data of images) last.parts.push({ inline_data: { mime_type: 'image/webp', data } });

  const model = body.tier === 'quick' ? MODEL_QUICK : MODEL;
  const stream = !body.json;
  const upstream = await fetch(endpoint(model, stream), {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-goog-api-key': KEY },
    body: JSON.stringify({ contents, generationConfig: body.json ? { responseMimeType: 'application/json' } : {} }),
  });
  if (!upstream.ok) {
    let msg = `Gemini returned ${upstream.status}`;
    try { const j = await upstream.json(); if (j.error && j.error.message) msg += ': ' + j.error.message.slice(0, 300); } catch {}
    console.error(msg);
    return json(res, upstream.status === 429 ? 429 : 502, { error: msg });
  }
  if (!stream) {
    const j = await upstream.json();
    const text = ((j.candidates && j.candidates[0] && j.candidates[0].content && j.candidates[0].content.parts) || []).map(p => p.text || '').join('');
    return json(res, 200, { text });
  }
  res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', 'x-accel-buffering': 'no' });
  Readable.fromWeb(upstream.body).pipe(res);
}

function limited(req) {
  const ip = (req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
  const now = Date.now(), list = (hits.get(ip) || []).filter(t => now - t < 60000);
  list.push(now); hits.set(ip, list);
  return list.length > RATE;
}

// ---- static files ----------------------------------------------------------
function serveFile(p, res) {
  let rel;
  try { rel = decodeURIComponent(p); } catch { return json(res, 400, { error: 'Bad path' }); }
  if (rel.endsWith('/')) rel += 'index.html';
  const file = path.join(PUBLIC, path.normalize(rel));
  if (!file.startsWith(PUBLIC + path.sep)) return json(res, 403, { error: 'Forbidden' });
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) return json(res, 404, { error: 'Not found' });
    res.writeHead(200, {
      'content-type': TYPES[path.extname(file)] || 'application/octet-stream',
      'content-length': st.size,
      'cache-control': /[\\/]b[\\/]/.test(file) ? 'public, max-age=86400' : 'no-cache',
      'x-content-type-options': 'nosniff',
    });
    fs.createReadStream(file).pipe(res);
  });
}

// ---- helpers ----------------------------------------------------------
function json(res, code, obj) { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); }
function readBody(req, max) {
  return new Promise((ok, no) => {
    let size = 0; const parts = [];
    req.on('data', c => { size += c.length; if (size > max) { no(new Error('too large')); req.destroy(); } else parts.push(c); });
    req.on('end', () => ok(Buffer.concat(parts).toString('utf8')));
    req.on('error', no);
  });
}
function signedIn(req) {
  const h = req.headers.authorization || '';
  if (!h.startsWith('Basic ')) return false;
  const [u, ...p] = Buffer.from(h.slice(6), 'base64').toString().split(':');
  return u === USER && p.join(':') === PASS;
}
function loadEnvFile(file) {
  if (!fs.existsSync(file)) return;
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$/);
    if (m && !(m[1] in process.env)) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
}
