// Exercise the production app in an installed Chrome, including real MP4 seeking.
// Node 22+; no npm dependencies. Run after npm run build.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile, writeFile, mkdir, mkdtemp, rm} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join, resolve, sep, extname} from 'node:path';

const root = resolve('dist/vitrivr-ng-min');
const output = resolve('tmp/video-qa');
await mkdir(output, {recursive: true});
const profile = await mkdtemp(join(tmpdir(), 'tibava-qa-'));
const mime = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.mp4': 'video/mp4', '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.json': 'application/json', '.ico': 'image/x-icon'};
const server = createServer(async (req, res) => {
  try {
    const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    const file = resolve(root, '.' + (extname(pathname) ? pathname : '/index.html'));
    if (!file.startsWith(root + sep)) { res.writeHead(403).end(); return; }
    const data = await readFile(file);
    res.setHeader('Content-Type', mime[extname(file)] || 'application/octet-stream');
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
const browser = spawn(process.argv[2] || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'],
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
  const exceptions = [];
  socket.onmessage = event => {
    const response = JSON.parse(event.data);
    if (response.id) { pending.get(response.id)?.(response); pending.delete(response.id); }
    if (response.method === 'Runtime.exceptionThrown') exceptions.push(response.params.exceptionDetails);
  };
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const requestId = ++id;
    const timeout = setTimeout(() => { pending.delete(requestId); reject(new Error(`CDP timeout: ${method}`)); }, 30000);
    pending.set(requestId, result => { clearTimeout(timeout); result.error ? reject(new Error(JSON.stringify(result.error))) : resolve(result.result); });
    socket.send(JSON.stringify({id: requestId, method, params, sessionId}));
  });
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
  const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
  const call = (method, params = {}) => send(method, params, sessionId);
  const evaluate = async expression => {
    const result = await call('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  };
  const waitFor = async (condition, label) => {
    const deadline = Date.now() + 15000;
    while (Date.now() < deadline) {
      if (await evaluate(condition)) return;
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    throw new Error(`Timed out: ${label}`);
  };
  const clickSearch = () => evaluate(`Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Search videos') && b.offsetParent !== null).click()`);
  const screenshot = async filename => {
    await evaluate('document.fonts.ready.then(() => new Promise(resolve => setTimeout(resolve, 250)))');
    const {data} = await call('Page.captureScreenshot', {format: 'png', captureBeyondViewport: false});
    await writeFile(join(output, filename), Buffer.from(data, 'base64'));
  };
  await call('Runtime.enable'); await call('Page.enable');
  await call('Emulation.setDeviceMetricsOverride', {width: 1365, height: 1000, deviceScaleFactor: 1, mobile: false});
  await call('Page.navigate', {url: origin});
  await waitFor('document.querySelectorAll(".result-link").length === 7', 'demo collection');
  await evaluate(`const field = document.querySelector('textarea'); field.value = 'a brown bear in a river'; field.dispatchEvent(new Event('input', {bubbles:true}));`);
  await clickSearch();
  await waitFor('document.querySelectorAll(".result-link").length === 5', 'text search');
  assert.match(await evaluate('document.querySelector(".result-link h3").textContent'), /Wildlife/);
  console.log('PASS scene description search: 5 bear segments');
  await screenshot('search-desktop.png');

  await evaluate('document.querySelectorAll(".result-link")[1].click()');
  await waitFor('location.pathname.includes("/video/wildlife") && document.querySelector("video")?.readyState >= 2 && !document.querySelector("video").seeking && Math.abs(document.querySelector("video").currentTime - 3) < 0.1', 'result seek');
  assert.equal(await evaluate('document.querySelectorAll(".segment").length'), 5);
  await evaluate('document.querySelectorAll(".segment")[2].click()');
  await waitFor('document.querySelector("video")?.readyState >= 2 && !document.querySelector("video").seeking && Math.abs(document.querySelector("video").currentTime - 6) < 0.1 && location.search.includes("time=6")', 'timeline seek');
  console.log('PASS result opens video at 00:03; timeline seeks to 00:06');
  await screenshot('video-desktop.png');
  await call('Page.reload');
  await waitFor('document.querySelector("video")?.readyState >= 2 && !document.querySelector("video").seeking && Math.abs(document.querySelector("video").currentTime - 6) < 0.1', 'refresh seek');
  await evaluate('document.querySelector(".back-link").click()');
  await waitFor('document.querySelectorAll(".result-link").length === 7', 'back to search');

  await evaluate('document.querySelectorAll("[role=tab]")[1].click()');
  await waitFor('!!document.querySelector("input[type=file]")', 'image tab');
  const {root: documentRoot} = await call('DOM.getDocument');
  const {nodeId} = await call('DOM.querySelector', {nodeId: documentRoot.nodeId, selector: 'input[type=file]'});
  await call('DOM.setFileInputFiles', {nodeId, files: [resolve('src/assets/demo/flowers-1.jpg')]});
  await waitFor('!!document.querySelector(".image-preview")', 'uploaded JPG decode');
  await clickSearch();
  await waitFor('document.querySelector(".result-link")?.getAttribute("href").includes("flowers-1")', 'image match');
  console.log('PASS JPG upload ranks the matching flower segment first');

  await evaluate(`(async () => {
    const image = new Image(); image.src = '/assets/demo/wildlife-1.jpg'; await image.decode();
    const canvas = document.createElement('canvas'); canvas.width = image.width; canvas.height = image.height;
    canvas.getContext('2d').drawImage(image, 0, 0);
    const png = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    const transfer = new DataTransfer(); transfer.items.add(new File([png], 'pasted-bear.png', {type:'image/png'}));
    document.dispatchEvent(new ClipboardEvent('paste', {clipboardData: transfer, bubbles: true, cancelable: true}));
  })()`);
  await waitFor('document.querySelector(".image-preview")?.textContent.includes("pasted-bear.png")', 'clipboard PNG decode');
  await clickSearch();
  await waitFor('document.querySelector(".result-link")?.getAttribute("href").includes("wildlife-1")', 'pasted screenshot match');
  console.log('PASS pasted PNG ranks the matching bear segment first');

  await evaluate('document.querySelectorAll("[role=tab]")[2].click()');
  await waitFor('!!document.querySelector("input[accept*=video]")', 'video search tab');
  const chooseVideo = async filename => {
    const {root} = await call('DOM.getDocument');
    const {nodeId} = await call('DOM.querySelector', {nodeId: root.nodeId, selector: 'input[accept*="video/mp4"]'});
    await call('DOM.setFileInputFiles', {nodeId, files: [resolve(filename)]});
  };
  await chooseVideo('src/assets/demo/wildlife.mp4');
  await waitFor('document.querySelectorAll(".query-frames img").length === 5', 'video frame extraction');
  await evaluate(`(async () => { const video = document.querySelector('.video-query-preview video'); video.muted = true; await video.play(); })()`);
  await waitFor('document.querySelector(".video-query-preview video").currentTime > 0.2', 'uploaded video preview playback');
  await evaluate('document.querySelector(".video-query-preview video").pause()');
  await clickSearch();
  await waitFor('document.querySelector(".result-link")?.getAttribute("href").includes("/video/wildlife")', 'uploaded bear video matches');
  console.log('PASS uploaded MP4 extracts five frames and returns matching bear clips');
  await screenshot('video-search-desktop.png');

  await evaluate('Array.from(document.querySelectorAll("button")).find(button => button.textContent.includes("Remove video")).click()');
  await chooseVideo('src/assets/demo/flowers.mp4');
  await waitFor('document.querySelectorAll(".query-frames img").length === 5', 'replacement video extraction');
  await clickSearch();
  await waitFor('document.querySelector(".result-link")?.getAttribute("href").includes("/video/flowers")', 'uploaded flower video matches');
  console.log('PASS replacing the video updates results to flower clips');

  await evaluate('Array.from(document.querySelectorAll("button")).find(button => button.textContent.includes("Remove video")).click()');
  await writeFile(join(output, 'invalid.mp4'), 'invalid video bytes');
  await chooseVideo(join(output, 'invalid.mp4'));
  await waitFor('document.querySelector("[role=alert]")?.textContent.includes("Cannot read this video")', 'invalid video handling');
  await chooseVideo('src/assets/demo/wildlife.mp4');
  await waitFor('document.querySelectorAll(".query-frames img").length === 5 && !document.querySelector("[role=alert]")', 'recovery after invalid video');
  await clickSearch();
  await waitFor('document.querySelector(".result-link")?.getAttribute("href").includes("/video/wildlife")', 'video search recovery');
  console.log('PASS invalid video shows an error and a valid replacement recovers');

  await call('Emulation.setDeviceMetricsOverride', {width: 390, height: 844, deviceScaleFactor: 1, mobile: true});
  await screenshot('search-mobile.png');
  assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'mobile horizontal overflow');
  assert.deepEqual(exceptions, [], 'browser runtime exceptions');
  console.log('PASS mobile layout and no browser runtime exceptions');
  console.log(`Screenshots: ${output}`);
} finally {
  socket?.close(); browser.kill(); server.close();
  if (resolve(profile).startsWith(resolve(tmpdir()) + sep) && profile.includes('tibava-qa-')) {
    await rm(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 300}).catch(() => {});
  }
}
