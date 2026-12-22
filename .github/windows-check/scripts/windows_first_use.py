from __future__ import annotations
import base64
import csv
import hashlib
import io
import json
import re
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit
STEPS = ('first-window', 'first-screen', 'free-audit', 'result', 'result-buttons', 'key-screen', 'close', 're-open')
STATUSES = ('PASS', 'FAIL', 'NOT PROVEN')
STEP_CAPS = dict(zip(STEPS, (45, 45, 120, 30, 240, 30, 30, 30)))
WALK_CAP = 540
ENGINE = 'http://127.0.0.1:8801'
GARBAGE = '00000000-0000-4000-8000-000000000000'
JARGON = {'crawl': 'read(?:s|ing)? (?:the |your )?(?:site|pages)|visit(?:s|ing)? .*pages', 'canonical': 'preferred (?:page|address|url)|main (?:page|address|url)', 'SERP': 'search (?:engine )?results (?:page|pages)'}
SECRET = re.compile('(?i)\\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\\b|\\b(?:key|token|secret|authorization|signature|password|cookie|set-cookie|(?:license|licence|api)[_-]key|(?:access|refresh|id)[_-]token|client[_-]secret)[\\"\']?\\s*[=:]\\s*(?:\\"[^\\"]*\\"|\'[^\']*\'|(?:Bearer\\s+)?[^\\s&#,}\\"\']+)|\\bBearer\\s+[^\\s,}\\"\']+|\\b[A-Za-z0-9_-]{32,}\\b')
URL = re.compile('(?:https?|wss?|tauri)://[^\\s<>\\"\']+', re.I)

def destination(raw: str) -> str:
    try:
        parsed = urlsplit(raw)
        if parsed.scheme not in ('http', 'https', 'ws', 'wss', 'tauri') or not parsed.hostname:
            return ''
        host = parsed.hostname.lower()
        if parsed.port:
            host += f':{parsed.port}'
        parts = unquote(parsed.path or '/').split('/')
        for (i, part) in enumerate(parts):
            if SECRET.search(part) or (i and parts[i - 1].lower() in ('key', 'token', 'secret', 'activate', 'activation')):
                parts[i] = '[redacted]'
        return host + '/'.join(parts)
    except ValueError:
        return ''

def scrub(value):
    if isinstance(value, str):
        value = URL.sub(lambda m: destination(m.group()), value)
        return SECRET.sub('[redacted]', value)
    if isinstance(value, dict):
        return {k: v if k == 'fingerprint' and isinstance(v, str) and re.fullmatch('[a-f0-9]{64}', v) else scrub(v) for (k, v) in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrub(v) for v in value]
    return value

def verdict(proven: bool, failures=()) -> str:
    return 'FAIL' if failures else 'PASS' if proven else 'NOT PROVEN'

def confusion_candidates(steps: list) -> list:
    found = []

    def add(priority, rule, step, evidence):
        item = {'priority': priority, 'rule': rule, 'step': step, 'evidence': evidence}
        if item not in found:
            found.append(item)
    for step in steps:
        name = step['name']
        for action in step.get('details', {}).get('buttons', []):
            if action.get('outcome') == 'DEAD BUTTON':
                add(1, 'dead-button', name, action['label'])
        for wait in step.get('details', {}).get('silent_waits', []):
            if wait['seconds'] > 5:
                add(2, 'silent-wait', name, f"No screen change for {wait['seconds']:.2f}s")
        for screen in step.get('observations', []):
            for line in (screen.get('title', '') + '\n' + screen.get('visible_text', '')).splitlines():
                if re.search('\\bDocket\\b', line, re.I):
                    add(3, 'old-name', name, line.strip())
            for card in screen.get('cards', []):
                for (word, explanation) in JARGON.items():
                    if re.search('\\b' + word + '(?:s|ed|ing)?\\b', card, re.I) and (not re.search(explanation, card, re.I)):
                        add(4, 'jargon', name, f'{word}: {card}')
            controls = [c for c in screen.get('controls', []) if not c.get('disabled') and c.get('kind', 'button') in ('button', 'a', 'summary')]
            main = screen.get('main_action')
            if main and controls:
                action = next((c for c in controls if c['id'] == main), None)
                if action and action['prominence'] < max((c['prominence'] for c in controls)):
                    add(5, 'main-action', name, action['label'] + ' is smaller or less prominent than another control')
            for run in screen.get('text_runs', []):
                if run['font_px'] < 11:
                    add(6, 'small-text', name, f"{run['font_px']:g}px: {run['text']}")
    return [dict(rank=i + 1, **item) for (i, item) in enumerate(sorted(found, key=lambda x: (x['priority'], STEPS.index(x['step']), x['evidence'])))]

class Report:

    def __init__(self, folder: Path):
        self.folder = folder
        self.started = time.monotonic()
        folder.mkdir(parents=True, exist_ok=True)
        self.data = {'schema_version': 1, 'platform': 'Windows', 'started_at': datetime.now(timezone.utc).isoformat(), 'steps': [], 'confusion_candidates': [], 'diagnostics': []}
        self.save()

    def diagnose(self, kind, value):
        item = scrub({'kind': kind, 'value': value, 'seconds': round(time.monotonic() - self.started, 3)})
        self.data['diagnostics'].append(item)
        self.save()
        print('[first-use] ' + json.dumps(item, ensure_ascii=True), flush=True)

    def record(self, name, seconds, observations, evidence, details=None, proven=False, failures=(), screenshot=None, screenshot_source=None):
        if name != STEPS[len(self.data['steps'])]:
            raise ValueError('First-use steps must be recorded in order')
        last = observations[-1] if observations else {}
        step = scrub({'number': len(self.data['steps']) + 1, 'name': name, 'status': verdict(proven, failures), 'seconds': round(seconds, 3), 'visible_text': last.get('visible_text', ''), 'controls': last.get('controls', []), 'changed': len({s.get('fingerprint') for s in observations}) > 1 if observations else None, 'screenshot': screenshot, 'screenshot_source': screenshot_source, 'evidence': list(evidence) + list(failures), 'details': details or {}, 'observations': observations})
        if not screenshot and step['status'] == 'PASS':
            step['status'] = 'NOT PROVEN'
            step['evidence'].append('No screenshot was captured')
        self.data['steps'].append(step)
        self.save()
        line = '; '.join((' '.join(e.split()) for e in step['evidence']))
        print(f"  {step['status']}  first use {step['number']}. {name}: " + line, flush=True)
        return step

    def save(self):
        self.data['confusion_candidates'] = confusion_candidates(self.data['steps'])
        target = self.folder / 'first-use-report.json'
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(target)

    def finish(self):
        self.save()
        print('CONFUSION CANDIDATES', flush=True)
        for item in self.data['confusion_candidates']:
            print(f"  {item['rank']}. {item['rule']} [{item['step']}]: " + ' '.join(item['evidence'].split()), flush=True)
        if not self.data['confusion_candidates']:
            print('  None found in the screens observed. Unreachable screens remain NOT PROVEN.', flush=True)
SNAPSHOT = "(() => {\n  window.__firstUseRefs ||= new Map();\n  const refs = window.__firstUseRefs;\n  const ref = e => { for (const [k,v] of refs) if(v===e) return k;\n                    const k=String(refs.size+1); refs.set(k,e); return k; };\n  const locator = e => {\n    if(e.id) return '#'+e.id;\n    const parts=[];\n    for(let p=e;p&&p!==document.body;p=p.parentElement) {\n      if(p.id) {parts.unshift('#'+p.id);break;}\n      const peers=[...p.parentElement.children].filter(c=>c.tagName===p.tagName);\n      parts.unshift(p.tagName.toLowerCase()+':nth-of-type('+(peers.indexOf(p)+1)+')');\n    }\n    return parts.join('>');\n  };\n  const visible = (e, rect=null) => {\n    if (!e || e.closest('[hidden]')) return false;\n    for(let p=e;p;p=p.parentElement) {\n      const s=getComputedStyle(p);\n      if(s.display==='none'||s.visibility==='hidden'||Number(s.opacity)===0) return false;\n    }\n    const r=rect||e.getBoundingClientRect();\n    const x=(Math.max(0,r.left)+Math.min(innerWidth,r.right))/2;\n    const y=(Math.max(0,r.top)+Math.min(innerHeight,r.bottom))/2;\n    if(r.width<=0||r.height<=0||r.bottom<=0||r.top>=innerHeight||r.right<=0||r.left>=innerWidth) return false;\n    const top=document.elementFromPoint(x,y);\n    return !!top && (e.contains(top)||top.contains(e));\n  };\n  const controls=[...document.querySelectorAll('button,a,summary,[role=button],input,select')]\n    .filter(e=>visible(e)).map(e=>{\n      const r=e.getBoundingClientRect(), s=getComputedStyle(e);\n      const primary=e.classList.contains('btn-primary') ? 2 : 1;\n      const clip=e.closest('.view')?.getBoundingClientRect();\n      return {ref:ref(e),id:e.id,locator:locator(e),label:(e.innerText||e.getAttribute('aria-label')||e.getAttribute('placeholder')||'').trim(),\n        kind:e.tagName.toLowerCase(),fold_open:e.tagName==='SUMMARY'?!!e.parentElement.open:null,disabled:!!e.disabled,href:e.getAttribute('href')||'',\n        centre_in_view:r.y+r.height/2>(clip?.top||0)&&r.y+r.height/2<(clip?.bottom||innerHeight),\n        rect:{x:r.x,y:r.y,w:r.width,h:r.height},font_px:parseFloat(s.fontSize),\n        prominence:primary*r.width*r.height*parseFloat(s.fontSize)};\n    });\n  const runs=[], nodes=[], cards=new Map(), walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);\n  while(walker.nextNode()) {\n    const n=walker.currentNode, e=n.parentElement, text=n.textContent.trim();\n    if(!text||['SCRIPT','STYLE','NOSCRIPT'].includes(e.tagName)) continue;\n    const range=document.createRange();range.selectNodeContents(n);\n    if(![...range.getClientRects()].some(r=>visible(e,r))) continue;\n    runs.push({text,font_px:parseFloat(getComputedStyle(e).fontSize)});\n    nodes.push({node:n,text});\n    const card=e.closest('.finding,.free-cat,.activate-card,.coverage,.hero,.start,.running,.free-buy,.free-unlock')||e;\n    cards.set(card,(cards.get(card)||'')+' '+text);\n  }\n  const text = sel => {const elements=[...document.querySelectorAll(sel)];\n    return nodes.filter(r=>elements.some(e=>e.contains(r.node))).map(r=>r.text).join(' ');};\n  const active=document.querySelector('.view.is-active');\n  const modal=visible(document.getElementById('activate'));\n  return {title:document.title,url:location.href,visible_text:runs.map(r=>r.text).join('\\n'),controls,text_runs:runs,\n    cards:[...cards.values()].map(s=>s.trim()),labels:[...document.querySelectorAll('label')]\n      .map(e=>nodes.filter(r=>e.contains(r.node)).map(r=>r.text).join(' ')).filter(Boolean),main_action:modal?'activate-submit':\n      active?.id==='view-start'?'run':active?.id==='view-results'?'save-card':null,\n    view:active?.id||'',boot:visible(document.getElementById('boot')),modal,\n    fields:{score:text('#score-num'),counts:text('#free-total, #free-cats .free-cat'),\n      top_problem:text('#free-worked-card .f-title'),fix:text('#free-worked-card .f-fix'),\n        locked:text('#free-unlock-line, #free-buy-lede, #free-cats .free-cat.has'),result_name:text('#result-name'),\n      progress:text('#running-phase, #log'),key_message:text('#activate-result')},\n    scroll:{y:active?.scrollTop||0,height:active?.scrollHeight||innerHeight,viewport:active?.clientHeight||innerHeight}};\n})()"
GUARD = "(() => {\n  'use strict';\n  if(window.__firstUseGuard) return true;\n  const core=window.__TAURI__?.core;\n  if(!core?.invoke) throw Error('The native bridge is unavailable');\n  window.__firstUseBlocked=[];\n  const safe = raw => {\n    try { const u=new URL(raw); if(!['http:','https:'].includes(u.protocol)) return '';\n      return u.host+decodeURIComponent(u.pathname).split('/').map((p,i,a)=>\n        /[a-z0-9_-]{32,}|[0-9a-f]{8}-[0-9a-f-]{27,}/i.test(p)||\n        /^(key|token|secret|activate|activation)$/i.test(a[i-1]||'')?'[redacted]':p).join('/');\n    } catch { return ''; }\n  };\n  const blocked=(kind,url)=>window.__firstUseBlocked.push({kind,destination:safe(String(url||''))});\n  const original=core.invoke.bind(core);\n  const guarded=(cmd,args)=>{\n    if(cmd==='open_path'||cmd.startsWith('plugin:opener|')) {\n      blocked(cmd,args?.path||args?.url); return Promise.resolve();\n    }\n    // Saving is real. Reveal would open Explorer after the save and is cancelled.\n    if(cmd==='reveal') { blocked('reveal',''); return Promise.resolve(); }\n    return original(cmd,args);\n  };\n  // Tauri freezes the core module. Its global namespace holds a writable\n  // reference to that module, so replace the reference with a forwarding copy.\n  window.__TAURI__.core={...core,invoke:guarded};\n  if(window.__TAURI__.core.invoke!==guarded) throw Error('Could not cancel native external opens');\n  const open=url=>{blocked('window.open',url);return null;};\n  window.open=open;\n  if(window.open!==open) throw Error('Could not cancel browser opens');\n  document.addEventListener('click',e=>{\n    const a=e.target.closest('a[href]');\n    if(a && !['#',''].includes(a.getAttribute('href'))) {\n      blocked('link',a.href);e.preventDefault();e.stopImmediatePropagation();\n    }\n  },true);\n  window.__firstUseGuard=true;return true;\n})()"

class BudgetExpired(TimeoutError):
    pass

def page_target(targets):
    pages = [p for p in targets if p.get('type') == 'page']
    for host in ('tauri.localhost', 'localhost'):
        for page in pages:
            parsed = urlsplit(page.get('url', ''))
            if parsed.scheme in ('http', 'https', 'tauri') and parsed.hostname == host:
                return page
    raise RuntimeError('No app page target at tauri.localhost or localhost')

class CDP:

    def __init__(self, port, budget=None, diagnose=None):
        import websocket
        self.budget = budget or (lambda : 5)
        if diagnose:
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version', timeout=min(2, self.budget())) as response:
                    version = json.load(response)
                diagnose('DevTools /json/version', {k: version[k] for k in ('Browser', 'Protocol-Version', 'User-Agent', 'V8-Version', 'WebKit-Version', 'webSocketDebuggerUrl') if k in version})
            except BudgetExpired:
                raise
            except Exception as exc:
                diagnose('DevTools /json/version error', f'{type(exc).__name__}: {exc}')
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=min(2, self.budget())) as response:
                pages = json.load(response)
        except Exception:
            if diagnose:
                diagnose('DevTools targets', 'Unavailable; the target list request did not answer')
            raise
        if diagnose:
            diagnose('DevTools targets', [{'type': p.get('type'), 'title': p.get('title'), 'url': destination(p.get('url', ''))} for p in pages])
        target = page_target(pages)
        if diagnose:
            diagnose('DevTools selected page', {'type': target.get('type'), 'title': target.get('title'), 'url': destination(target.get('url', ''))})
        self.ws = websocket.create_connection(target['webSocketDebuggerUrl'], timeout=min(3, self.budget()), suppress_origin=True)
        self.sequence = 0
        try:
            self.call('Page.enable')
        except Exception:
            try:
                self.close()
            except Exception:
                pass
            raise

    def call(self, method, params=None):
        deadline = time.monotonic() + min(5, self.budget())
        self.ws.settimeout(min(3, self.budget()))
        self.sequence += 1
        self.ws.send(json.dumps({'id': self.sequence, 'method': method, 'params': params or {}}))
        while time.monotonic() < deadline:
            self.ws.settimeout(min(deadline - time.monotonic(), self.budget()))
            reply = json.loads(self.ws.recv())
            if reply.get('id') == self.sequence:
                if 'error' in reply:
                    raise RuntimeError(f'CDP {method} failed')
                return reply.get('result', {})
        raise TimeoutError(f'CDP {method} did not answer')

    def evaluate(self, expression):
        reply = self.call('Runtime.evaluate', {'expression': expression, 'returnByValue': True})
        if 'exceptionDetails' in reply:
            raise RuntimeError('The screen probe could not run')
        return reply.get('result', {}).get('value')

    def mouse(self, x, y):
        for kind in ('mousePressed', 'mouseReleased'):
            self.call('Input.dispatchMouseEvent', {'type': kind, 'x': x, 'y': y, 'button': 'left', 'clickCount': 1})

    def press(self, control):
        rect = self.evaluate('(() => {const e=window.__firstUseRefs.get(' + json.dumps(control['ref']) + ');if(!e?.isConnected)return null;const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()')
        if not rect:
            raise RuntimeError('The control left the screen')
        self.mouse(rect['x'], rect['y'])

    def fill(self, control, text):
        self.press(control)
        for kind in ('keyDown', 'keyUp'):
            self.call('Input.dispatchKeyEvent', {'type': kind, 'key': 'a', 'code': 'KeyA', 'modifiers': 2, 'windowsVirtualKeyCode': 65})
        self.call('Input.insertText', {'text': text})

    def scroll(self, amount):
        self.call('Input.dispatchMouseEvent', {'type': 'mouseWheel', 'x': 450, 'y': 500, 'deltaX': 0, 'deltaY': amount})

    def pixels(self):
        return base64.b64decode(self.call('Page.captureScreenshot', {'format': 'png'})['data'])

    def close(self):
        self.ws.close(timeout=0)

def process_image(pid):
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(4096, False, pid)
    if not handle:
        if ctypes.get_last_error() == 87:
            return ''
        raise OSError('Could not read process image')
    try:
        size = wintypes.DWORD(32768)
        path = ctypes.create_unicode_buffer(size.value)
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            code = wintypes.DWORD()
            if kernel.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != 259:
                return ''
            raise OSError('Could not read process image')
        return path.value
    finally:
        kernel.CloseHandle(handle)

def installed_processes(folder: Path, tracked_pids=(), timeout=20) -> list:
    ps = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, timeout=timeout, creationflags=134217728)
    if ps.returncode:
        raise RuntimeError('Could not list app and engine processes')
    base = str(folder).replace('/', '\\').lower().rstrip('\\') + '\\'
    (found, rows_seen) = ([], 0)
    for row in csv.reader(io.StringIO(ps.stdout)):
        if len(row) < 2 or not row[1].isdigit():
            continue
        rows_seen += 1
        pid = int(row[1])
        if row[0].lower() not in ('docket.exe', 'docket-render.exe') and pid not in tracked_pids:
            continue
        exe = process_image(pid)
        if not exe:
            continue
        if exe.replace('/', '\\').lower().startswith(base) or pid in tracked_pids:
            found.append({'pid': pid, 'exe': exe})
    if not rows_seen:
        raise RuntimeError('The process list contained no readable PIDs')
    return found

def wm_close(hwnd):
    import ctypes
    user32 = ctypes.windll.user32
    user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    if not user32.PostMessageW(hwnd, 16, 0, 0):
        raise RuntimeError('WM_CLOSE could not be sent')

def dismiss_dialog(hwnd):
    import ctypes
    user32 = ctypes.windll.user32
    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.SetForegroundWindow(hwnd)
    user32.keybd_event(27, 0, 0, 0)
    user32.keybd_event(27, 0, 2, 0)

class Walk:

    def __init__(self, shot_dir, folder, port, started, app, launch, windows, fixture_url):
        self.report = Report(shot_dir)
        (self.folder, self.port, self.started) = (folder, port, started)
        (self.app, self.launch, self.windows, self.fixture_url) = (app, launch, windows, fixture_url)
        self.cdp = None
        self.attached = False
        self.samples = []
        self.image = None
        self.image_source = None
        self.result_score = None
        self.result_seen = False
        self.original_result = None
        self.sensitive = False
        self.local_start = time.monotonic()
        self.walk_deadline = None
        self.step_deadline = None
        self.attach_deadline = None
        self.attach_failed = False
        self.next_attach_diagnostic = 0
        self.next_probe_diagnostic = 0

    def remaining(self):
        deadlines = [d for d in (self.walk_deadline, self.step_deadline) if d is not None]
        remaining = min(deadlines) - time.monotonic() if deadlines else WALK_CAP
        if remaining <= 0:
            raise BudgetExpired('The first-use time limit was reached')
        return remaining

    def attach_remaining(self):
        left = min(self.remaining(), self.attach_deadline - time.monotonic())
        if left <= 0:
            self.attach_failed = True
            raise BudgetExpired('DevTools attach reached its 45s limit')
        return left

    def pause(self, seconds):
        time.sleep(min(seconds, self.remaining()))
        self.remaining()

    def mine(self):
        shell = str(self.folder / 'docket.exe').lower()
        return [w for w in self.windows() if (w['exe'] or '').lower() == shell and w['w'] >= 300 and (w['h'] >= 200)]

    def connect(self):
        self.remaining()
        if not self.cdp:
            if self.attach_failed:
                raise RuntimeError('DevTools attach was not proven within 45s; see diagnostics')
            if self.attach_deadline is None:
                self.attach_deadline = time.monotonic() + 45
            due = time.monotonic() >= self.next_attach_diagnostic
            if due:
                self.next_attach_diagnostic = time.monotonic() + 10
                self.report.diagnose('DevTools endpoint', f'http://127.0.0.1:{self.port}/json')
                self.report.diagnose('Engine URL used by the UI', ENGINE)
            try:
                self.cdp = CDP(self.port, budget=self.attach_remaining, diagnose=self.report.diagnose if due else None)
            except Exception as exc:
                if due:
                    self.report.diagnose('DevTools attach error', f'{type(exc).__name__}: {exc}')
                raise
            self.cdp.budget = self.remaining
            self.attach_deadline = None
            self.attached = True
            self.report.diagnose('DevTools attach', 'Connected to the app page')
        return self.cdp

    def screen(self):
        self.remaining()
        cdp = self.connect()
        screen = cdp.evaluate(SNAPSHOT)
        if not isinstance(screen, dict):
            raise RuntimeError('No readable page')
        if not self.sensitive:
            try:
                self.image = cdp.pixels()
                self.image_source = 'CDP Page.captureScreenshot'
            except BudgetExpired:
                raise
            except Exception:
                (self.image, self.image_source) = self.fallback()
        self.remaining()
        screen['at'] = round(time.monotonic() - self.local_start, 3)
        screen['pixels_observed'] = bool(self.image) and (not self.sensitive)
        screen['pixel_source'] = self.image_source if screen['pixels_observed'] else None
        screen['fingerprint'] = hashlib.sha256((self.image or b'') + json.dumps([screen['visible_text'], screen['controls']], sort_keys=True).encode()).hexdigest()
        screen['native_windows'] = [{'hwnd': w['hwnd'], 'title': w['title'], 'cls': w['cls']} for w in self.windows() if w.get('pid') == self.app.pid]
        self.samples.append(screen)
        return screen

    def fallback(self):
        if self.sensitive and self.mine():
            return (None, None)
        try:
            import ctypes
            import io
            from ctypes import wintypes
            from PIL import ImageGrab
            mine = self.mine()
            if mine:
                rect = wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(ctypes.c_void_p(mine[0]['hwnd']), ctypes.byref(rect))
                image = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
            else:
                image = ImageGrab.grab(all_screens=True)
            out = io.BytesIO()
            image.save(out, format='PNG')
            return (out.getvalue(), 'ImageGrab fallback')
        except Exception:
            return (None, None)

    def wait(self, predicate, seconds, tolerate=False):
        deadline = time.monotonic() + min(seconds, self.remaining())
        while time.monotonic() < deadline:
            try:
                screen = self.screen()
                self.remaining()
                if predicate(screen):
                    return screen
            except BudgetExpired:
                raise
            except Exception as exc:
                if not tolerate or self.attach_failed:
                    raise
                if time.monotonic() >= self.next_probe_diagnostic:
                    self.report.diagnose('Page probe error', f'{type(exc).__name__}: {exc}')
                    self.next_probe_diagnostic = time.monotonic() + 10
                if self.cdp:
                    try:
                        self.cdp.close()
                    except Exception:
                        pass
                    self.cdp = None
            self.pause(min(0.5, max(0, deadline - time.monotonic())))
        return None

    def control(self, screen, identifier):
        control = next((c for c in screen['controls'] if c['id'] == identifier and (not c['disabled'])), None)
        if not control:
            raise RuntimeError(f'The visible control {identifier} was not reachable')
        return control

    def shot(self, name):
        if self.image:
            (self.report.folder / name).write_bytes(self.image)
            return (name, self.image_source)
        return (None, None)

    def step(self, name, action):
        if self.walk_deadline is None:
            self.walk_deadline = time.monotonic() + WALK_CAP
        (self.samples, self.image, self.image_source) = ([], None, None)
        self.local_start = time.monotonic()
        self.step_deadline = min(self.walk_deadline, self.local_start + STEP_CAPS[name])
        (details, evidence, failures, proven) = ({}, [], [], False)
        try:
            self.remaining()
            proven = bool(action(details, evidence, failures))
            self.remaining()
        except BudgetExpired as exc:
            proven = False
            evidence.append(f'NOT PROVEN: {exc}; step cap {STEP_CAPS[name]}s, walk cap {WALK_CAP}s')
            if name == 'first-window' and (not self.cdp):
                self.attach_failed = True
                self.report.diagnose('DevTools attach stopped', 'No readable app page within 45s')
        except Exception as exc:
            evidence.append(f'Could not complete this step: {type(exc).__name__}: {exc}')
        if not self.image and (not self.sensitive) and (time.monotonic() < self.step_deadline):
            (self.image, self.image_source) = self.fallback()
        if proven and time.monotonic() >= self.step_deadline:
            proven = False
            evidence.append('The step reached its time limit while capturing evidence')
        number = len(self.report.data['steps']) + 1
        (shot, source) = self.shot(f'{number:02d}-{name}.png')
        return self.report.record(name, time.monotonic() - self.local_start, self.samples, evidence, details, proven, failures, shot, source)

    def begin(self):
        if self.walk_deadline is None:
            self.walk_deadline = time.monotonic() + WALK_CAP
        self.report.diagnose('Engine URL used by the UI', ENGINE)
        self.report.diagnose('HTTP calls', 'The walk reads DevTools; audit and licence requests use the UI')
        self.step('first-window', self.first_window)
        self.step('first-screen', self.first_screen)

    def complete(self):
        for (name, action) in zip(STEPS[2:], (self.audit, self.result, self.buttons, self.key, self.close, self.reopen)):
            self.step(name, action)
        self.report.finish()
        return self.app

    def first_window(self, details, evidence, failures):
        screen = self.wait(lambda s: bool(s['visible_text'].strip()) and bool(self.mine()), 45, tolerate=True)
        if not screen:
            evidence.append('Could not observe real window content through DevTools within 45s')
            if not self.mine():
                failures.append('No app window appeared within 45s')
            return False
        title = self.mine()[0]['title']
        screen['title'] = title
        details.update(seconds_to_content=round(time.monotonic() - self.started, 3), window_title=title, docket_words=[line for line in (title + '\n' + screen['visible_text']).splitlines() if re.search('\\bDocket\\b', line, re.I)])
        evidence.append(f"Real content after {details['seconds_to_content']:.2f}s; window title {title!r}; Docket words: {details['docket_words']}")
        return True

    def leave_tour(self, screen):
        skip = next((c for c in screen['controls'] if c['id'] == 'tour-skip' and (not c['disabled'])), None)
        if not skip:
            return screen
        self.cdp.press(skip)
        screen = self.wait(lambda s: not any((c['id'] == 'tour-skip' for c in s['controls'])), 10)
        if not screen:
            raise RuntimeError('Skip tour did not close the welcome tour')
        return screen

    def first_screen(self, details, evidence, failures):
        if self.attach_failed:
            raise RuntimeError('DevTools attach failed; see diagnostics')
        screen = self.wait(lambda s: not s['boot'] and bool(s['controls']), 45, tolerate=True)
        if not screen:
            evidence.append('Could not observe a ready first screen within 45s')
            if self.samples and self.samples[-1].get('boot'):
                failures.append('The startup screen was still showing')
            return False
        self.cdp.evaluate(GUARD)
        details['welcome_tour'] = any((c['id'] == 'tour-skip' for c in screen['controls']))
        screen = self.leave_tour(screen)
        main = self.control(screen, 'offer-free-run' if screen['modal'] else 'run')
        details.update(main_button=main['label'], first_action='Enter the website address and press ' + main['label'])
        evidence.append(f"The first action button reads {main['label']!r}; all visible words and controls are in the report")
        return True

    def audit(self, details, evidence, failures):
        self.report.diagnose('Engine audit URL used by the UI', ENGINE + '/audits')
        screen = self.screen()
        self.cdp.evaluate(GUARD)
        if screen['modal']:
            self.cdp.press(self.control(screen, 'offer-free-run'))
            screen = self.wait(lambda s: not s['modal'], 5)
            if not screen:
                raise RuntimeError('The free audit button did not close the key screen')
        self.cdp.fill(self.control(screen, 'url'), self.fixture_url)
        screen = self.screen()
        started = time.monotonic()
        self.cdp.press(self.control(screen, 'run'))
        initial = self.screen()
        (last_change, previous) = (0.0, initial['fingerprint'])
        first_progress = round(time.monotonic() - started, 3) if initial['view'] == 'view-running' and initial['fields']['progress'] else None
        waits = []
        details['silent_waits'] = waits
        missing_pixels = not initial.get('pixels_observed', True)
        previous_pixels = not missing_pixels
        while True:
            screen = self.screen()
            elapsed = time.monotonic() - started
            pixels = screen.get('pixels_observed', True)
            missing_pixels |= not pixels
            if not pixels or not previous_pixels:
                (last_change, previous) = (elapsed, screen['fingerprint'])
            elif screen['fingerprint'] != previous:
                if elapsed - last_change > 5:
                    waits.append({'start_seconds': round(last_change, 3), 'seconds': round(elapsed - last_change, 3)})
                (last_change, previous) = (elapsed, screen['fingerprint'])
            previous_pixels = pixels
            if first_progress is None and screen['view'] == 'view-running' and screen['fields']['progress']:
                first_progress = round(elapsed, 3)
            if screen['view'] == 'view-results' and screen['fields']['score']:
                self.result_seen = True
                self.result_score = screen['fields']['score']
                self.result_name = screen['fields'].get('result_name', '')
                details['seconds_to_result'] = round(elapsed, 3)
                break
            if elapsed >= 120:
                failures.append('No visible result appeared within 120s')
                break
            self.pause(0.5)
        if previous_pixels and elapsed - last_change > 5:
            waits.append({'start_seconds': round(last_change, 3), 'seconds': round(elapsed - last_change, 3)})
        details['seconds_to_first_progress'] = first_progress
        evidence.append(f"First progress: {first_progress!r}s; result: {details.get('seconds_to_result')!r}s; silent waits over 5s: {waits}")
        if first_progress is None:
            evidence.append('No progress text was observed, including if the result arrived between samples')
        if missing_pixels:
            evidence.append('Some pixel samples were missing, so screen changes are not fully proven')
        return self.result_seen and first_progress is not None and (not missing_pixels)

    def scan_result(self):
        self.cdp.scroll(-100000)
        self.pause(0.25)
        screens = []
        for _ in range(60):
            screen = self.screen()
            if screen['view'] != 'view-results' or screen['modal']:
                raise RuntimeError('The result screen is not open')
            screens.append(screen)
            pos = screen['scroll']
            if pos['y'] + pos['viewport'] >= pos['height'] - 2:
                break
            self.cdp.scroll(max(200, pos['viewport'] * 0.65))
            self.pause(0.25)
        else:
            raise RuntimeError('The result was too long to read in 60 viewports')
        return screens

    def result(self, details, evidence, failures):
        if not self.result_seen:
            raise RuntimeError('The free audit did not reach a result')
        screens = self.scan_result()
        for field in ('score', 'counts', 'top_problem', 'fix', 'locked'):
            details[field] = '\n'.join(dict.fromkeys((s['fields'][field] for s in screens if s['fields'][field])))
        self.original_result = dict(details)
        self.result_name = next((s['fields']['result_name'] for s in screens if s['fields'].get('result_name')), '')
        missing = [field for (field, value) in details.items() if not value]
        evidence.append(f"Displayed score: {details['score']}; counts: {details['counts']}; top problem: {details['top_problem']}; fix: {details['fix']}; locks: {details['locked']}")
        if missing:
            evidence.append('Could not read: ' + ', '.join(missing))
        for (i, screen) in enumerate(screens, 1):
            self.cdp.scroll(screen['scroll']['y'] - self.samples[-1]['scroll']['y'])
            self.pause(0.25)
            self.screen()
            self.shot(f'04-result-view-{i:02d}.png')
        self.cdp.scroll(-100000)
        self.pause(0.25)
        self.screen()
        return not missing

    def dismiss_messages(self):
        for window in self.windows():
            if window.get('pid') == self.app.pid and window['cls'] == '#32770':
                self.close_box(window['hwnd'])

    def close_box(self, hwnd):
        if hwnd not in {w['hwnd'] for w in self.windows()}:
            return
        dismiss_dialog(hwnd)
        for _ in range(20):
            if hwnd not in {w['hwnd'] for w in self.windows()}:
                return
            self.pause(0.25)
        raise RuntimeError('A message box stayed open after Escape')

    def restore_result(self):
        self.dismiss_messages()
        screen = self.leave_tour(self.screen())
        if screen['modal']:
            self.cdp.press(self.control(screen, 'activate-close'))
            screen = self.wait(lambda s: not s['modal'], 5)
        if screen and screen['view'] == 'view-results':
            return
        self.cdp.press(self.control(screen, 'tab-audit'))
        screen = self.wait(lambda s: s['view'] in ('view-start', 'view-results'), 10)
        if not screen:
            raise RuntimeError('Could not return to New audit')
        if screen['view'] == 'view-results':
            return
        self.cdp.scroll(-100000)
        self.pause(0.25)
        for _ in range(60):
            screen = self.screen()
            recent = next((c for c in screen['controls'] if c['locator'].startswith('#recent-list>') and (self.fixture_url.rstrip('/') in c['label'] or (getattr(self, 'result_name', '') and self.result_name in c['label']))), None)
            if recent:
                self.cdp.press(recent)
                if self.wait(lambda s: s['view'] == 'view-results', 20):
                    self.cdp.scroll(-100000)
                    if self.wait(lambda s: bool(s['fields']['score']), 5):
                        return
                break
            pos = screen['scroll']
            if pos['y'] + pos['viewport'] < pos['height'] - 2:
                self.cdp.scroll(500)
            self.pause(0.5)
        raise RuntimeError('The last audit was not reachable from Recent audits')

    def locate_result_control(self, original):
        for screen in self.scan_result():
            control = next((c for c in screen['controls'] if c['locator'] == original['locator'] and c.get('centre_in_view', True)), None)
            if control:
                self.cdp.scroll(screen['scroll']['y'] - self.samples[-1]['scroll']['y'])
                self.pause(0.25)
                return self.control_by_ref(control['ref'])
        raise RuntimeError('The original result button is no longer reachable')

    def control_by_ref(self, ref):
        return next((c for c in self.screen()['controls'] if c['ref'] == ref))

    def buttons(self, details, evidence, failures):
        if not self.result_seen:
            raise RuntimeError('There is no result whose buttons can be pressed')
        self.restore_result()
        self.cdp.evaluate(GUARD)
        controls = {}
        for screen in self.scan_result():
            for c in screen['controls']:
                if c['kind'] in ('button', 'a', 'summary'):
                    controls[c['ref']] = c
        details['visible_buttons'] = [c['label'] for c in controls.values()]
        details['buttons'] = actions = []
        evidence.append('Visible buttons and links: ' + ', '.join(details['visible_buttons']))
        for original in controls.values():
            action = {'label': original['label'], 'id': original['id'], 'status': 'NOT PROVEN', 'outcome': '', 'destination': '', 'seconds': 0, 'screenshot': None}
            actions.append(action)
            started = time.monotonic()
            try:
                self.restore_result()
                control = self.locate_result_control(original)
                if control['disabled']:
                    raise RuntimeError('The button is disabled')
                self.cdp.evaluate('window.__firstUseBlocked=[]')
                before = self.screen()
                windows_before = {w['hwnd'] for w in self.windows()}
                self.cdp.press(control)
                (changed, blocked, dialog) = (None, [], None)
                deadline = time.monotonic() + 7
                while time.monotonic() < deadline:
                    screen = self.screen()
                    blocked = self.cdp.evaluate('window.__firstUseBlocked') or []
                    new = [w for w in self.windows() if w['hwnd'] not in windows_before]
                    dialog = next((w for w in new if w.get('pid') == self.app.pid), None)
                    if blocked or dialog:
                        break
                    new_words = Counter(screen['visible_text'].splitlines()) - Counter(before['visible_text'].splitlines())
                    fold = next((c.get('fold_open') for c in screen['controls'] if c['ref'] == control['ref']), None)
                    if new_words or (screen['view'], screen['modal']) != (before['view'], before['modal']) or (fold is not None and fold != control.get('fold_open')):
                        changed = screen
                        break
                    self.pause(0.25)
                if blocked:
                    action.update(status='PASS', outcome='External open cancelled', destination=destination('https://' + blocked[0]['destination']) if blocked[0]['destination'] else '')
                    if not action['destination']:
                        action.update(status='NOT PROVEN', outcome='Open cancelled but no web destination was observed')
                elif dialog:
                    action.update(status='PASS', outcome='Opened native window: ' + dialog['title'])
                    (self.image, self.image_source) = self.fallback()
                elif changed:
                    action.update(status='PASS', outcome='Screen changed: ' + changed['visible_text'])
                else:
                    action.update(status='FAIL', outcome='DEAD BUTTON')
                    failures.append('DEAD BUTTON: ' + control['label'])
                (action['screenshot'], _) = self.shot(f'05-result-buttons-{len(actions):02d}.png')
                if dialog:
                    self.close_box(dialog['hwnd'])
            except BudgetExpired:
                raise
            except Exception as exc:
                action['status'] = 'FAIL' if action['outcome'] == 'DEAD BUTTON' else 'NOT PROVEN'
                action['outcome'] = f'Could not press or observe: {type(exc).__name__}: {exc}'
            action['seconds'] = round(time.monotonic() - started, 3)
            evidence.append(f"{action['label']}: {action['status']} {action['outcome']} {action['destination']}")
        return bool(actions) and all((a['status'] == 'PASS' for a in actions))

    def key(self, details, evidence, failures):
        self.report.diagnose('Engine licence URL used by the UI', ENGINE + '/licence')
        screen = self.leave_tour(self.screen())
        if screen['modal']:
            self.cdp.press(self.control(screen, 'activate-close'))
            screen = self.wait(lambda s: not s['modal'], 5)
        opener = self.control(screen, 'activate-open')
        details['opened_with'] = opener['label']
        self.cdp.press(opener)
        screen = self.wait(lambda s: s['modal'], 5)
        if not screen:
            raise RuntimeError('The key screen did not open')
        details['labels'] = screen.get('labels', []) + [c['label'] for c in screen['controls']]
        self.sensitive = True
        self.image = None
        try:
            return self.submit_key(screen, details, evidence, failures)
        finally:
            try:
                self.cdp.fill(self.control(self.screen(), 'activate-key'), '')
                self.sensitive = False
                self.screen()
            except Exception:
                (self.image, self.image_source) = (None, None)
                evidence.append('No key screenshot: the field could not be cleared')

    def submit_key(self, screen, details, evidence, failures):
        self.cdp.fill(self.control(screen, 'activate-key'), GARBAGE)
        started = time.monotonic()
        self.cdp.press(self.control(self.screen(), 'activate-submit'))
        screen = self.wait(lambda s: bool(s['fields']['key_message']) and 'checking' not in s['fields']['key_message'].lower(), 30)
        if not screen:
            failures.append('No final key message appeared within 30s')
            return False
        details.update(message=screen['fields']['key_message'], seconds_to_message=round(time.monotonic() - started, 3))
        evidence.append(f"Opened with {details['opened_with']!r}; {details['message']!r} after {details['seconds_to_message']:.2f}s")
        if not any((word in details['message'].lower() for word in ('not recognised', 'not accepted'))):
            failures.append('The garbage key did not get a visible refusal message')
        return True

    def close(self, details, evidence, failures):
        self.dismiss_messages()
        mine = self.mine()
        if not mine:
            raise RuntimeError('No app window was present to close')
        processes = installed_processes(self.folder, timeout=min(20, self.remaining()))
        details['before'] = processes
        engine = str(self.folder / 'docket' / 'docket.exe').replace('/', '\\').lower()
        if not any((p['exe'].replace('/', '\\').lower() == engine for p in processes)):
            evidence.append('The engine process was not seen before close')
            engine_seen = False
        else:
            engine_seen = True
        if self.cdp:
            try:
                self.screen()
            except BudgetExpired:
                raise
            except Exception as exc:
                evidence.append(f'Pre-close screen unavailable: {type(exc).__name__}: {exc}')
        started = time.monotonic()
        wm_close(mine[0]['hwnd'])
        remaining = processes
        tracked = {p['pid'] for p in processes}
        while time.monotonic() - started < 15:
            timeout = min(20, self.remaining(), 15 - (time.monotonic() - started))
            remaining = installed_processes(self.folder, tracked, timeout=timeout)
            tracked.update((p['pid'] for p in remaining))
            if not remaining:
                break
            self.pause(0.25)
        details.update(remaining=remaining, seconds_to_exit=round(time.monotonic() - started, 3), method='WM_CLOSE')
        (self.image, self.image_source) = self.fallback()
        evidence.append(f"WM_CLOSE; app and engine process list after {details['seconds_to_exit']:.2f}s: {remaining}")
        if remaining or details['seconds_to_exit'] > 15:
            failures.append('The app and its engine did not exit within 15s')
        self.samples.append({'at': round(time.monotonic() - self.local_start, 3), 'visible_text': '', 'controls': [], 'title': '', 'fingerprint': 'window-closed' if not remaining else 'still-running'})
        return engine_seen and (not remaining)

    def reopen(self, details, evidence, failures):
        close_step = self.report.data['steps'][6]
        if close_step['status'] != 'PASS':
            raise RuntimeError('Close was not proven, so a clean relaunch cannot be claimed')
        if self.cdp:
            try:
                self.cdp.close()
            except Exception:
                pass
        self.cdp = None
        self.attach_deadline = None
        self.attach_failed = False
        self.next_attach_diagnostic = 0
        self.next_probe_diagnostic = 0
        self.app = self.launch()
        self.sensitive = False
        screen = self.wait(lambda s: not s['boot'] and bool(s['controls']) and bool(self.mine()), 30, tolerate=True)
        if not screen:
            evidence.append('Could not observe ready content after relaunch within 30s')
            if not self.mine():
                failures.append('The relaunched app showed no window')
            return False
        self.cdp.evaluate(GUARD)
        details['welcome_tour_again'] = any((c['id'] == 'tour-skip' for c in screen['controls']))
        if details['welcome_tour_again']:
            failures.append('The welcome tour opened again on the second start')
            screen = self.leave_tour(screen)
        details['result_on_launch'] = screen['view'] == 'view-results' and bool(screen['fields']['score'])
        if not self.result_seen:
            raise RuntimeError('No completed audit from this walk exists to compare')
        if (self.original_result or {}).get('locked') and (not details['result_on_launch']):
            details['result_available'] = False
            main = self.control(screen, 'run')
            evidence.append(f"A free audit is held for a key, not listed. The start screen is ready: {main['label']!r}")
            return not failures
        try:
            self.restore_result()
            screens = self.scan_result()
            score = next((s['fields']['score'] for s in screens if s['fields']['score']), '')
            top = next((s['fields']['top_problem'] for s in screens if s['fields']['top_problem']), '')
            details.update(result_available=True, score=score, top_problem=top)
            if score != self.result_score or (self.original_result and top != self.original_result['top_problem']):
                failures.append('The reopened result does not match the last audit')
        except BudgetExpired:
            raise
        except Exception as exc:
            details['result_available'] = False
            failures.append(f'The last result was not available after relaunch: {type(exc).__name__}: {exc}')
        evidence.append(f"Result on launch: {details['result_on_launch']}; result available: {details['result_available']}")
        return details['result_available']

def unavailable(shot_dir: Path, reason: str):
    report = Report(shot_dir)
    report.diagnose('Desktop unavailable', reason)
    for name in STEPS:
        report.record(name, 0, [], [reason])
    report.finish()
    return report
