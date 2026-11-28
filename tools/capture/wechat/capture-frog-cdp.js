// Local-only save-state capture from an existing WMPFDebugger CDP proxy.
// Node.js 22+. Usage: node capture-frog-cdp.js player-a [private-output-directory]
// Only use for your own game on your own device. No game requests are sent.
// This public revision records selected save-related data, not raw login traffic.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const STATE_COMMANDS = new Set([
  "easteregg.load",
  "client.load_role",
  "clover.load_clovers",
  "client.load_decorate",
  "item.load_items",
  "pray.load_grays",
  "task.load",
  "task.load_list",
  "guest.load_drawing",
  "item.load_shop_info",
  "mail.load",
  "client.load_events",
  "album.load_new",
  "item.load_handbook",
  "encytravel.load",
  "encyclopedia.load",
  "album.load_all",
  "guest.load",
  "greetcard.load",
  "share.load",
  "cooking.load_cooking",
  "lottery.load",
  "wishingpool.load",
  "furniture.load_furniture",
  "furniture.load_tumbler",
  "furniture.load_compost",
  "furniture.load_pocket",
  "furniture.load_flowerpot",
  "animpicture.load",
  "story.load",
  "visit.load",
  "travel.load_note",
  "calendar.load",
  "calendar.load_note",
  "annual.load",
  "travel.load_gift",
  "album.load_recover",
  "museum.load",
  "mail.load_mails",
  "album.load",
  "album.load_by_id_list"
]);
const PRIVATE_KEYS = new Set(['token','ptoken','game_token','access_token','refresh_token',
  'session_key','password','authorization','cookie']);
const dir = path.resolve(process.argv[3] || path.join(os.homedir(), 'frog-capture'));
const label = (process.argv[2] || 'player-a').replace(/[^a-zA-Z0-9_-]/g, '_');
const stamp = new Date().toISOString().replace(/[:.]/g, '-');
const output = path.join(dir, 'wechat-' + label + '-' + stamp + '-LOCAL_ONLY.jsonl');
fs.mkdirSync(dir, {recursive: true});
const writer = fs.createWriteStream(output, {flags: 'wx', encoding: 'utf8', mode: 0o600});
const ws = new WebSocket('ws://127.0.0.1:62000');
const commands = new Set();
const pending = new Map();
const MAX_BYTES = 100 * 1024 * 1024;
let received = 0, sent = 0, bytes = 0, stopped = false, enabled = false;
const timer = setTimeout(() => {
  if (!enabled) stop('No Network.enable acknowledgement after 45 seconds; check target and debugger', 2);
}, 45000);
function stop(reason, code = 0) {
  if (stopped) return;
  stopped = true;
  clearTimeout(timer);
  process.exitCode = code;
  console.log(reason + '. Received=' + received + ', sent=' + sent + '; saved ' + bytes + ' bytes.');
  console.log('Private save-state log: ' + output);
  console.log('Commands: ' + [...commands].sort().join(', '));
  try { ws.close(); } catch {}
  writer.end();
}
function scrub(value) {
  if (Array.isArray(value)) return value.map(scrub);
  if (value && typeof value === 'object') return Object.fromEntries(
    Object.entries(value).filter(([k]) => !PRIVATE_KEYS.has(k.toLowerCase()))
      .map(([k,v]) => [k,scrub(v)]));
  return value;
}
writer.on('error', () => stop('Cannot write private output file', 1));
ws.addEventListener('open', () => {
  console.log('Connected to local debugger; enabling Network events...');
  ws.send(JSON.stringify({id:8452001, method:'Network.enable', params:{}}));
});
ws.addEventListener('message', event => {
  if (stopped) return;
  let eventMsg;
  try { eventMsg = JSON.parse(event.data); } catch { return; }
  if (eventMsg.id === 8452001) {
    if (eventMsg.error) return stop('Network.enable failed; check debugger compatibility', 2);
    enabled = true;
    clearTimeout(timer);
    console.log('Network enabled. Collect initial game sync, then open album photos.');
    return;
  }
  if (!enabled || !['Network.webSocketFrameReceived','Network.webSocketFrameSent'].includes(eventMsg.method)) return;
  const frame = eventMsg.params?.response;
  if (frame?.opcode !== 1 || typeof frame.payloadData !== 'string') return;
  let msg;
  try { msg = JSON.parse(frame.payloadData); } catch { return; }
  if (!msg || typeof msg !== 'object' || Array.isArray(msg)) return;
  const requestId = String(eventMsg.params.requestId ?? '');
  const key = Number.isInteger(msg.session) ? JSON.stringify([requestId,msg.session]) : null;
  const kind = eventMsg.method.endsWith('Received') ? 'recv' : 'send';
  let command = msg.cmd, message;
  if (kind === 'send') {
    if (key === null) return;
    pending.delete(key);
    if (!STATE_COMMANDS.has(command)) return;
    pending.set(key,command);
    // Request metadata only, never request payloads.
    message = {cmd:command,session:msg.session};
  } else {
    if (typeof command === 'string') {
      if (!STATE_COMMANDS.has(command) || !Object.hasOwn(msg,'data')) return;
      message = {cmd:command,data:scrub(msg.data)};
    } else {
      if (key === null) return;
      command = pending.get(key);
      pending.delete(key);
      if (!STATE_COMMANDS.has(command) || !Object.hasOwn(msg,'data')) return;
      message = {session:msg.session,data:scrub(msg.data)};
    }
  }
  const line = JSON.stringify({time:new Date().toISOString(),kind,requestId,message}) + '\n';
  const size = Buffer.byteLength(line);
  if (bytes + size > MAX_BYTES) return stop('Capture limit reached');
  bytes += size;
  writer.write(line);
  const first = !commands.has(command);
  commands.add(command);
  if (kind === 'recv') received++; else sent++;
  if (first || (received+sent)%50 === 0) console.log(kind + ': ' + command + ' (records=' + (received+sent) + ')');
});
ws.addEventListener('error', () => stop('Cannot connect to local debugger', 2));
ws.addEventListener('close', () => {if (!stopped) stop('Debugger connection closed', received ? 0 : 2);});
process.on('SIGINT', () => stop('Capture stopped', received ? 0 : 2));
console.log('Local use only. Save-state logs still contain personal game data; never upload them.');
