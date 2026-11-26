// Rebuild the checked-in demo index from the two local MP4s. No npm dependencies.
// Usage: node scripts/index-demo.mjs [path-to-chrome]
import {createServer} from 'node:http';
import {readFile, writeFile, mkdtemp, rm} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join, resolve, sep} from 'node:path';

const root = resolve('src/assets/demo');
const browserPath = process.argv[2] || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const profile = await mkdtemp(join(tmpdir(), 'tibava-index-'));
const server = createServer(async (req, res) => {
  try {
    if (req.url === '/') { res.end('<!doctype html><title>TiBaVA demo indexer</title>'); return; }
    const file = resolve(root, '.' + decodeURIComponent(req.url));
    if (!file.startsWith(root + sep)) { res.writeHead(403).end(); return; }
    const data = await readFile(file);
    res.setHeader('Content-Type', file.endsWith('.mp4') ? 'video/mp4' : 'image/jpeg');
    res.setHeader('Accept-Ranges', 'bytes');
    const range = req.headers.range?.match(/^bytes=(\d+)-(\d*)$/);
    if (range) {
      const start = Number(range[1]); const end = range[2] ? Number(range[2]) : data.length - 1;
      res.writeHead(206, {'Content-Range': `bytes ${start}-${end}/${data.length}`, 'Content-Length': end - start + 1});
      res.end(data.subarray(start, end + 1));
    } else { res.setHeader('Content-Length', data.length); res.end(data); }
  } catch { res.writeHead(404).end(); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const browser = spawn(browserPath, ['--headless=new', '--disable-gpu', '--no-first-run',
  '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'],
  {windowsHide: true, stdio: ['ignore', 'ignore', 'pipe']});
let socket;
try {
  const endpoint = await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error('Chrome did not start')), 20000);
    browser.once('error', reject);
    browser.stderr.on('data', data => {
      const match = data.toString().match(/DevTools listening on (ws:\/\/\S+)/);
      if (match) { clearTimeout(timeout); resolve(match[1]); }
    });
  });
  socket = new WebSocket(endpoint);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  let id = 0;
  const pending = new Map();
  socket.onmessage = event => {
    const response = JSON.parse(event.data);
    if (response.id) { pending.get(response.id)?.(response); pending.delete(response.id); }
  };
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const requestId = ++id;
    const timer = setTimeout(() => { pending.delete(requestId); reject(new Error(`Timed out: ${method}`)); }, 30000);
    pending.set(requestId, result => { clearTimeout(timer); result.error ? reject(new Error(JSON.stringify(result.error))) : resolve(result.result); });
    socket.send(JSON.stringify({id: requestId, method, params, sessionId}));
  });
  const {targetId} = await send('Target.createTarget', {url: origin});
  const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
  await send('Page.enable', {}, sessionId);
  await send('Page.navigate', {url: origin}, sessionId);
  const videos = [
    {id: 'flowers', title: 'Flowers', file: 'flowers.mp4',
      description: 'Orange pink flowers blooming in a green garden. Time lapse close up of buds, petals, leaves, nature and plants.'},
    {id: 'wildlife', title: 'Wildlife by the river', file: 'wildlife.mp4',
      description: 'A brown bear walks in a river with birds and seagulls. Wildlife, animals, water, trees, grass and the outdoors.'}
  ];
  const catalog = [];
  for (const item of videos) {
    const result = await send('Runtime.evaluate', {
      expression: `(${async function(item, origin) {
        const video = document.createElement('video');
        video.muted = true;
        video.preload = 'auto';
        document.body.appendChild(video);
        video.src = origin + '/' + item.file;
        await new Promise((resolve, reject) => { video.onloadeddata = resolve; video.onerror = () => reject(new Error('Cannot decode ' + item.file)); });
        const duration = video.duration;
        const frames = [];
        for (let start = 0; start < duration; start += 3) {
          await new Promise(resolve => {
            video.onseeked = resolve;
            video.currentTime = Math.min(start + 0.2, duration - 0.05);
          });
          // Wait for a newly presented frame at the seek target before drawing it.
          const presented = new Promise(resolve => video.requestVideoFrameCallback((_, metadata) => resolve(metadata)));
          await video.play();
          const metadata = await presented;
          video.pause();
          const canvas = document.createElement('canvas');
          canvas.width = 320; canvas.height = Math.round(320 * video.videoHeight / video.videoWidth);
          canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
          const jpeg = canvas.toDataURL('image/jpeg', 0.85);
          const image = new Image(); image.src = jpeg; await image.decode();
          const small = document.createElement('canvas'); small.width = 8; small.height = 8;
          const ctx = small.getContext('2d'); ctx.drawImage(image, 0, 0, 8, 8);
          const rgba = ctx.getImageData(0, 0, 8, 8).data;
          const descriptor = Array.from(rgba).filter((_, index) => index % 4 !== 3);
          frames.push({start, end: Math.min(start + 3, duration), jpeg, descriptor, capturedTime: video.currentTime, frameTime: metadata.mediaTime});
        }
        video.remove();
        return {duration, frames};
      }.toString()})(${JSON.stringify(item)}, ${JSON.stringify(origin)})`,
      awaitPromise: true, returnByValue: true
    }, sessionId);
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
    const {duration, frames} = result.result.value;
    if (frames.some(frame => Math.abs(frame.capturedTime - Math.min(frame.start + 0.2, duration - 0.05)) > 0.4)) {
      throw new Error(`Incorrect decoded timestamps for ${item.id}. Check MP4 byte-range support.`);
    }
    if (frames.length > 1 && new Set(frames.map(frame => frame.jpeg)).size === 1) {
      throw new Error(`All ${item.id} thumbnails are identical: frame extraction failed.`);
    }
    const segments = [];
    for (const [i, frame] of frames.entries()) {
      const filename = `${item.id}-${i}.jpg`;
      await writeFile(join(root, filename), Buffer.from(frame.jpeg.split(',')[1], 'base64'));
      segments.push({id: `${item.id}-${i}`, videoId: item.id, start: frame.start, end: frame.end,
        thumbnailUrl: `assets/demo/${filename}`, description: item.description, descriptor: frame.descriptor});
    }
    catalog.push({id: item.id, title: item.title, mediaUrl: `assets/demo/${item.file}`, duration, segments});
    console.log(`${item.title}: ${duration.toFixed(2)} seconds, ${segments.length} indexed segments`);
  }
  await writeFile(join(root, 'index.json'), JSON.stringify(catalog, null, 2) + '\n');
} finally {
  socket?.close(); browser.kill(); server.close();
  // Only the freshly created, task-specific temporary browser profile is removed.
  if (resolve(profile).startsWith(resolve(tmpdir()) + sep) && profile.includes('tibava-index-')) {
    await rm(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 300}).catch(() => {});
  }
}
