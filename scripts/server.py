"""Small, account-local HTTP surface. Only the office assets and projections are served."""
from __future__ import annotations

import contextlib
import gzip
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import socket
import threading
import time
from urllib.parse import urlsplit

import backend
import limits
import office_data

STATIC = Path(__file__).resolve().parents[1] / 'assets' / 'office'
ASSETS = {'index.html': 'text/html', 'app.js':'application/javascript',
          'room.js':'application/javascript', 'pixels.js':'application/javascript',
          'style.css':'text/css'}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
       "form-action 'none'; object-src 'none'")


def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8')


class Office:
    def __init__(self, root, home, codex, demo):
        self.root, self.home, self.codex, self.demo = root, home, codex, demo
        self.prefs = root/'hidden.json'
        self.index = root/'index'/'sessions.db'
        self.lock = threading.RLock()
        self.until = 0
        self.cache = {}
        self.hidden = set()
        if not demo and backend.local(self.prefs,False) and self.prefs.stat().st_size < 1048576:
            with contextlib.suppress(ValueError, OSError, TypeError):
                values = json.loads(self.prefs.read_text('utf-8'))
                if isinstance(values,list):
                    self.hidden = {s for s in values if isinstance(s,str) and office_data.SESSION.fullmatch(s)}
        self.child = None
        self.folders = {}
        self.started = 0

    def sync(self):
        if self.demo:
            return
        folders = backend.sources(self.home,self.codex)
        if self.folders == folders and (not folders or (self.child and self.child.poll() is None)):
            return
        backend.stop(self.child)
        self.child = None
        if folders:
            if time.monotonic()-self.started < 15 and self.folders == folders:
                raise RuntimeError('Indexer failed to start')
            self.started = time.monotonic()
            self.child = backend.launch(self.root,folders)
        self.folders = folders

    def close(self):
        with self.lock:
            backend.stop(self.child)
            self.child = None

    def snapshot(self):
        with self.lock:
            if self.until>time.monotonic():
                return self.cache
            data = dict(generatedAt=int(time.time()),nodes=[],ledger=[],warnings=[])
            if not self.demo:
                try:
                    self.sync()
                    if not self.folders:
                        data['warnings'].append('当前账号尚无 Codex 或 Antigravity 记录。创建会话后会自动检测。')
                    else:
                        data = office_data.build(self.home,hidden=self.hidden,index=self.index,codex_home=self.codex)
                        if not self.index.exists() or (not data['nodes'] and time.monotonic()-self.started<12):
                            data['warnings'].append('正在建立本地索引，稍后会自动刷新。')
                except Exception:
                    data['warnings']=['本地索引暂不可用。请运行 office.py doctor 检查数据源和索引器。']
            self.cache=data
            self.until=time.monotonic()+2.5
            return data

    def visibility(self, update=None):
        with self.lock:
            if update is not None:
                if self.demo or not isinstance(update,dict) or set(update) != {'hidden','id'}:
                    raise ValueError()
                sid=update['id']
                if not isinstance(sid,str) or not office_data.SESSION.fullmatch(sid) or type(update['hidden'])!=bool:
                    raise ValueError()
                next_hidden = set(self.hidden)
                if update['hidden']:
                    if not any(n['id']==sid and not n['parentId'] for n in self.snapshot()['nodes']):
                        raise ValueError()
                    next_hidden.add(sid)
                else:
                    next_hidden.discard(sid)
                backend.save(self.prefs,json.dumps(sorted(next_hidden)))
                self.hidden=next_hidden
                self.until=0
            return {'hidden':sorted(self.hidden)}


class Server(ThreadingHTTPServer):
    allow_reuse_address=False
    daemon_threads=True

    def server_bind(self):
        if backend.WIN:
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

    def __init__(self,port,office):
        self.office=office
        self.secret=secrets.token_hex(32)
        self.ident=secrets.token_hex(16)
        self.cookie=secrets.token_hex(32)
        super().__init__(('127.0.0.1',port),Handler)
        self.address=f'127.0.0.1:{self.server_port}'
        self.cookie_name=f'ao_{self.server_port}'

    def handle_error(self, request, client_address):
        # Neither a request URL nor a local traceback belongs in an access log.
        pass


class Handler(BaseHTTPRequestHandler):
    server_version='AgentsOffice'
    sys_version=''
    timeout=8

    def log_message(self,*args):
        pass

    def reply(self,code,body=b'',mime='text/plain',headers=None):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','private, no-store')
        self.send_header('Content-Security-Policy',CSP)
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        for k,v in (headers or {}).items():
            self.send_header(k,v)
        if len(body)>2048 and 'gzip' in [e.strip() for e in self.headers.get('Accept-Encoding','').split(',')]:
            body=gzip.compress(body,compresslevel=2)
            self.send_header('Content-Encoding','gzip')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        if self.command!='HEAD':
            self.wfile.write(body)

    def respond(self,value):
        self.reply(200,encode(value),'application/json')

    def route(self):
        s=self.server
        app=s.office
        if (self.headers.get_all('Host')!=[s.address] or
            self.headers.get('Origin') not in (None,'http://'+s.address) or
            self.headers.get('Sec-Fetch-Site','none') not in ('none','same-origin')):
            return self.reply(403)
        path=urlsplit(self.path).path
        post=self.command=='POST'
        if not post and path=='/ping':
            return self.respond({'office':s.ident})
        if not post and secrets.compare_digest(path.encode(),('/enter/'+s.secret).encode()):
            return self.reply(303,headers={'Location':'/office/'+('?demo=1' if app.demo else ''),
                'Set-Cookie':f'{s.cookie_name}={s.cookie}; Path=/office; HttpOnly; SameSite=Strict'})
        if post and path=='/shutdown' and secrets.compare_digest(
                self.headers.get('X-Office-Key','').encode(),s.secret.encode()):
            self.respond({'stopping':True})
            threading.Thread(target=s.shutdown,daemon=True).start()
            return
        cookies=SimpleCookie()
        with contextlib.suppress(CookieError):
            cookies.load(self.headers.get('Cookie',''))
        key=cookies.get(s.cookie_name)
        if not key or not secrets.compare_digest(key.value.encode(),s.cookie.encode()):
            return self.reply(403,b'Open Agents Office with the local launcher.')
        if post:
            if path!='/office/hidden.json' or self.headers.get_content_type()!='application/json':
                return self.reply(405)
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<=512:
                return self.reply(400)
            return self.respond(app.visibility(json.loads(self.rfile.read(length))))
        if path in ('/office','/office/'):
            path='/office/index.html'
        asset=path.removeprefix('/office/')
        if path.startswith('/office/') and asset in ASSETS:
            return self.reply(200,(STATIC/asset).read_bytes(),ASSETS[asset])
        if path=='/office/data.json':
            return self.respond(app.snapshot())
        if path=='/office/hidden.json':
            return self.respond(app.visibility())
        for agent in ('codex','antigravity'):
            if path==f'/office/quota/{agent}.json':
                return self.respond({} if app.demo else limits.quota(agent,app.codex))
        self.reply(404)

    def do_GET(self):
        try:
            self.route()
        except (ValueError,TypeError,UnicodeError):
            self.reply(400)
        except OSError:
            self.reply(503)

    do_POST=do_HEAD=do_GET
