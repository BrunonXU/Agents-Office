#!/usr/bin/env python3
"""Start or reopen the local Agents Office. Only the Python standard library is needed."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import webbrowser

import backend
from server import Office, Server

HERE = Path(__file__).resolve()


def profile(demo):
    home = Path.home().resolve()
    if not backend.local(home):
        raise RuntimeError('A local user profile is required.')
    root = backend.private_dir(home/'.agents-office')
    codex = home/'.codex'
    if not demo and os.environ.get('CODEX_HOME'):
        codex = Path(os.environ['CODEX_HOME']).expanduser()
        if (not codex.is_absolute() or '..' in codex.parts or
            (backend.WIN and not codex.is_relative_to(home))):
            raise RuntimeError('Use a local absolute CODEX_HOME in your profile.')
    return Office(root,home,codex,demo)


@contextmanager
def startup_lock(root):
    with (root/'launcher.lock').open('a+b') as f:
        if backend.WIN:
            import msvcrt
            if not f.tell():
                f.write(b'0')
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX)
        try:
            yield
        finally:
            if backend.WIN:
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def control(port, key=None):
    connection = http.client.HTTPConnection('127.0.0.1',port,timeout=1)
    try:
        if key is None:
            connection.request('GET','/ping')
        else:
            connection.request('POST','/shutdown',headers={'X-Office-Key':key})
        response=connection.getresponse()
        return json.loads(response.read(1024)) if response.status==200 else {}
    finally:
        connection.close()


def current(file):
    if not backend.local(file,False):
        return None
    try:
        state=json.loads(file.read_text(encoding='utf-8'))
        port=state['port']
        if (type(port)==int and 0<port<=65535 and len(state['secret'])==64 and
            control(port).get('office')==state['ident']):
            return state
    except (ValueError,KeyError,TypeError,OSError,http.client.HTTPException,AttributeError):
        pass
    return None


def serve(app,file,requested):
    try:
        server=Server(requested if requested is not None else (17872 if app.demo else 17871),app)
    except OSError:
        if requested is not None:
            raise
        server=Server(0,app)
    try:
        app.sync()
        if app.child:
            time.sleep(.4)
            if app.child.poll() is not None:
                raise RuntimeError('Indexer unavailable.')
        def finish(*_):
            raise KeyboardInterrupt()
        signal.signal(signal.SIGTERM,finish)
        backend.save(file,json.dumps(dict(port=server.server_port,secret=server.secret,ident=server.ident)))
        server.serve_forever(poll_interval=.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()
        if file.is_file() and json.loads(file.read_text('utf-8')).get('ident')==server.ident:
            file.unlink(missing_ok=True)


def start(app, file, args):
    if not app.demo:
        found=backend.sources(app.home,app.codex)
        print('Local sources:', ', '.join(found) or 'none yet',flush=True)
        if found:
            print(f'Checking AgentsView {backend.VERSION}...',flush=True)
            backend.executable(app.root)
    cmd=[sys.executable,'-B',str(HERE),'_serve']
    if args.port is not None:
        cmd+=['--port',str(args.port)]
    if args.demo:
        cmd.append('--demo')
    flags={}
    if backend.WIN:
        flags['creationflags']=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        flags['start_new_session']=True
    child=subprocess.Popen(cmd,cwd=app.root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,**flags)
    for _ in range(600):
        if child.poll() is not None:
            raise RuntimeError('Could not start. Check the port and run office.py doctor.')
        state=current(file)
        if state:
            return state
        time.sleep(.1)
    child.terminate()
    raise RuntimeError('Timed out starting Agents Office.')


def stop(file,state):
    if not state:
        print('Agents Office is already stopped.')
        return
    if not control(state['port'],state['secret']).get('stopping'):
        raise RuntimeError('Could not stop this instance.')
    for _ in range(150):
        if not file.exists():
            print('Agents Office stopped.')
            return
        time.sleep(.1)
    raise RuntimeError('Timed out stopping Agents Office.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',nargs='?',default='start',choices=['start','status','stop','doctor','_serve'])
    parser.add_argument('--demo',action='store_true',help='Isolated fictional office, no agents or download')
    parser.add_argument('--port',type=int,help='Loopback port for a new instance (0 = any free port)')
    parser.add_argument('--no-open',action='store_true',help='Start without a browser or printing an access link')
    parser.add_argument('--show-url',action='store_true',help='Print the private launch link in this terminal only')
    args=parser.parse_args()
    if args.port is not None and not 0<=args.port<=65535:
        parser.error('Invalid port.')
    if not backend.WIN:
        os.umask(0o077)
    app=profile(args.demo)
    file=app.root/('demo.json' if args.demo else 'live.json')
    if args.action=='_serve':
        serve(app,file,args.port)
        return
    with startup_lock(app.root):
        state=current(file)
        if args.action in ('status','doctor'):
            if args.action=='doctor':
                print('Platform:',backend.target(), 'Python:',sys.version.split()[0])
                print('Local sources:',', '.join(backend.sources(app.home,app.codex)) or 'none')
                print('Local index:', 'present' if app.index.is_file() else 'not yet created')
            print('Agents Office:', 'running on loopback port '+str(state['port']) if state else 'stopped')
            return
        if args.action=='stop':
            stop(file,state)
            return
        if not state:
            state=start(app,file,args)
    print('Agents Office is running on local port',state['port'])
    url=f"http://127.0.0.1:{state['port']}/enter/{state['secret']}"
    if args.show_url:
        print(url)
    elif not args.no_open:
        if webbrowser.open(url,new=2):
            print('Opened in your default browser.')
        else:
            print('Browser unavailable. For a private local link, run this command with --show-url.')


if __name__=='__main__':
    try:
        main()
    except (OSError,RuntimeError,subprocess.SubprocessError,ValueError,http.client.HTTPException) as exc:
        detail=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        print('Agents Office:',detail,file=sys.stderr)
        sys.exit(1)
