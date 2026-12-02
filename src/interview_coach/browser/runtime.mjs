#!/usr/bin/env node
// InterviewCoach Browser Runtime: local HTTP-to-CDP bridge for the dedicated Chrome session.

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import net from 'node:net';
import { URL } from 'node:url';

const PORT = parseInt(process.env.INTERVIEW_BROWSER_PROXY_PORT || '3457', 10);
const CHROME_PORTS = String(process.env.INTERVIEW_CHROME_PORTS || '9222')
  .split(',')
  .map((value) => parseInt(value.trim(), 10))
  .filter((value) => value > 0 && value < 65536);

let WS;
if (typeof globalThis.WebSocket !== 'undefined') {
  WS = globalThis.WebSocket;
} else {
  try {
    WS = (await import('ws')).default;
  } catch {
    console.error('[InterviewCoach Browser Runtime] Node.js 22+ or the ws package is required.');
    process.exit(1);
  }
}

let ws = null;
let cmdId = 0;
let connectingPromise = null;
let chromePort = null;
let chromeWsUrl = null;
const pending = new Map();
const sessions = new Map();

function checkPort(port, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const socket = net.createConnection(port, '127.0.0.1');
    const timer = setTimeout(() => {
      socket.destroy();
      resolve(false);
    }, timeoutMs);
    socket.once('connect', () => {
      clearTimeout(timer);
      socket.destroy();
      resolve(true);
    });
    socket.once('error', () => {
      clearTimeout(timer);
      resolve(false);
    });
  });
}

async function getChromeVersion(port) {
  try {
    const response = await fetch(`http://127.0.0.1:${port}/json/version`, {
      signal: AbortSignal.timeout(2000),
    });
    if (!response.ok) return null;
    const data = await response.json();
    return data.webSocketDebuggerUrl ? data : null;
  } catch {
    return null;
  }
}

async function discoverChrome() {
  for (const port of CHROME_PORTS) {
    if (await checkPort(port)) {
      const version = await getChromeVersion(port);
      if (version?.webSocketDebuggerUrl) {
        return { port, wsUrl: version.webSocketDebuggerUrl, product: version.Browser || null };
      }
    }
  }
  return null;
}

function sendCDP(method, params = {}, sessionId = null) {
  return new Promise((resolve, reject) => {
    if (!ws || (ws.readyState !== WS.OPEN && ws.readyState !== 1)) {
      reject(new Error('Chrome CDP is not connected'));
      return;
    }
    const id = ++cmdId;
    const message = { id, method, params };
    if (sessionId) message.sessionId = sessionId;
    const timer = setTimeout(() => {
      pending.delete(id);
      reject(new Error(`CDP command timeout: ${method}`));
    }, 30000);
    pending.set(id, { resolve, reject, timer });
    ws.send(JSON.stringify(message));
  });
}

async function connect() {
  if (ws && (ws.readyState === WS.OPEN || ws.readyState === 1)) return;
  if (connectingPromise) return connectingPromise;

  const discovered = await discoverChrome();
  if (!discovered) {
    throw new Error('Dedicated Chrome debug session not found. Run scripts/windows/start_nowcoder_browser.ps1.');
  }
  chromePort = discovered.port;
  chromeWsUrl = discovered.wsUrl;

  connectingPromise = new Promise((resolve, reject) => {
    ws = new WS(chromeWsUrl);
    const cleanup = () => {
      ws.removeEventListener?.('open', onOpen);
      ws.removeEventListener?.('error', onError);
    };
    const onOpen = () => {
      cleanup();
      connectingPromise = null;
      resolve();
    };
    const onError = (event) => {
      cleanup();
      connectingPromise = null;
      ws = null;
      reject(new Error(event.message || 'Chrome CDP connection failed'));
    };
    const onMessage = (event) => {
      const raw = typeof event === 'string' ? event : event.data || event;
      const message = JSON.parse(raw.toString());
      if (message.method === 'Target.attachedToTarget') {
        sessions.set(message.params.targetInfo.targetId, message.params.sessionId);
      }
      if (message.id && pending.has(message.id)) {
        const item = pending.get(message.id);
        clearTimeout(item.timer);
        pending.delete(message.id);
        if (message.error) item.reject(new Error(message.error.message || 'CDP command failed'));
        else item.resolve(message);
      }
    };
    const onClose = () => {
      ws = null;
      chromePort = null;
      chromeWsUrl = null;
      sessions.clear();
    };

    if (ws.on) {
      ws.on('open', onOpen);
      ws.on('error', onError);
      ws.on('close', onClose);
      ws.on('message', onMessage);
    } else {
      ws.addEventListener('open', onOpen);
      ws.addEventListener('error', onError);
      ws.addEventListener('close', onClose);
      ws.addEventListener('message', onMessage);
    }
  });
  return connectingPromise;
}

async function ensureSession(targetId) {
  if (sessions.has(targetId)) return sessions.get(targetId);
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const response = await sendCDP('Target.attachToTarget', { targetId, flatten: true });
      const sessionId = response.result?.sessionId;
      if (sessionId) {
        sessions.set(targetId, sessionId);
        return sessionId;
      }
    } catch (error) {
      if (attempt === 2) throw error;
    }
    await new Promise((resolve) => setTimeout(resolve, 300));
  }
  throw new Error(`Unable to attach to target ${targetId}`);
}

async function waitForLoad(sessionId, timeoutMs = 15000) {
  await sendCDP('Page.enable', {}, sessionId);
  return new Promise((resolve) => {
    let finished = false;
    const done = (value) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      clearInterval(interval);
      resolve(value);
    };
    const timer = setTimeout(() => done('timeout'), timeoutMs);
    const interval = setInterval(async () => {
      try {
        const response = await sendCDP('Runtime.evaluate', {
          expression: 'document.readyState',
          returnByValue: true,
        }, sessionId);
        if (response.result?.result?.value === 'complete') done('complete');
      } catch {}
    }, 400);
  });
}

function sendJson(response, data, status = 200) {
  response.statusCode = status;
  response.setHeader('Content-Type', 'application/json; charset=utf-8');
  response.end(JSON.stringify(data));
}

function validateHttpUrl(value) {
  const url = new URL(value);
  if (!['http:', 'https:'].includes(url.protocol)) throw new Error('Only HTTP(S) URLs are allowed');
  return url.toString();
}

async function readBody(request) {
  let body = '';
  for await (const chunk of request) body += chunk;
  return body;
}

const server = http.createServer(async (request, response) => {
  const parsed = new URL(request.url, `http://127.0.0.1:${PORT}`);
  try {
    if (request.method !== 'GET' && request.method !== 'POST') {
      sendJson(response, { error: 'Method not allowed' }, 405);
      return;
    }

    if (parsed.pathname === '/health') {
      const connected = Boolean(ws && (ws.readyState === WS.OPEN || ws.readyState === 1));
      sendJson(response, {
        status: 'ok',
        runtime: 'interview-coach',
        connected,
        chromePort,
        sessions: sessions.size,
      });
      return;
    }

    await connect();

    if (parsed.pathname === '/targets') {
      const result = await sendCDP('Target.getTargets');
      sendJson(response, result.result.targetInfos.filter((item) => item.type === 'page'));
      return;
    }

    if (parsed.pathname === '/new') {
      const url = validateHttpUrl(parsed.searchParams.get('url') || 'https://www.nowcoder.com/');
      const background = ['1', 'true'].includes(parsed.searchParams.get('background') || '0');
      const result = await sendCDP('Target.createTarget', { url, background });
      sendJson(response, { targetId: result.result.targetId });
      return;
    }

    const targetId = parsed.searchParams.get('target');
    if (!targetId) {
      sendJson(response, { error: 'target is required' }, 400);
      return;
    }
    const sessionId = await ensureSession(targetId);

    if (parsed.pathname === '/navigate') {
      const url = validateHttpUrl(parsed.searchParams.get('url') || '');
      await sendCDP('Page.enable', {}, sessionId);
      await sendCDP('Page.navigate', { url }, sessionId);
      const loadState = await waitForLoad(sessionId);
      sendJson(response, { ok: true, loadState, url });
      return;
    }

    if (parsed.pathname === '/eval' && request.method === 'POST') {
      const expression = await readBody(request);
      const result = await sendCDP('Runtime.evaluate', {
        expression,
        awaitPromise: true,
        returnByValue: true,
        userGesture: false,
      }, sessionId);
      if (result.result?.exceptionDetails) {
        sendJson(response, { error: result.result.exceptionDetails.text || 'Evaluation failed' }, 400);
        return;
      }
      sendJson(response, { value: result.result?.result?.value ?? null });
      return;
    }

    if (parsed.pathname === '/info') {
      const result = await sendCDP('Runtime.evaluate', {
        expression: '({url: location.href, title: document.title, readyState: document.readyState})',
        returnByValue: true,
      }, sessionId);
      sendJson(response, result.result?.result?.value || {});
      return;
    }

    if (parsed.pathname === '/close') {
      await sendCDP('Target.closeTarget', { targetId });
      sessions.delete(targetId);
      sendJson(response, { ok: true });
      return;
    }

    if (parsed.pathname === '/screenshot') {
      const file = path.resolve(parsed.searchParams.get('file') || '');
      if (!file) throw new Error('file is required');
      await sendCDP('Page.enable', {}, sessionId);
      const result = await sendCDP('Page.captureScreenshot', { format: 'png' }, sessionId);
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, Buffer.from(result.result.data, 'base64'));
      sendJson(response, { ok: true, file });
      return;
    }

    sendJson(response, { error: 'Not found' }, 404);
  } catch (error) {
    sendJson(response, { error: error.message || String(error) }, 500);
  }
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`[InterviewCoach Browser Runtime] http://127.0.0.1:${PORT}`);
});

