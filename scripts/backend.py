"""Discover local providers and run one isolated, authenticated AgentsView index."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import stat
import subprocess
import tarfile
import tempfile
from urllib.request import Request, urlopen
import zipfile

VERSION = '0.52.0'
RELEASE = f'https://github.com/kenn-io/agentsview/releases/download/v{VERSION}'
# SHA-256 digests from the upstream release. Never execute an unchecked download.
DIGESTS = {
    'darwin_amd64': '8746c96fa68d664f70fc44a6ba6c2f3976f1657795924fbc81eef10ddc7a45d0',
    'darwin_arm64': 'f4af99e22b956e5450675c1b9ff37b196218f838d283a186cd0852c891827be0',
    'linux_amd64': '2435b7ef4029297aeeee9dd3c36cfd9a0b77f83562d8fe763849d97c18c38489',
    'linux_arm64': '215795f34084ec63c41e08c45a23310608be72bf710757d75a14187f17fdf741',
    'windows_amd64': '3da189b7c3be02447c25381d8f7dacd5dea9620b23145143cc1fe6373204d066',
    'windows_arm64': 'ef2162c52471f01f07e91c29890062b4f34e98b86158a52d665145e15b926879',
}
WIN = os.name == 'nt'
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def target():
    arch = platform.machine().lower()
    arch = {'amd64':'amd64', 'x86_64':'amd64', 'aarch64':'arm64', 'arm64':'arm64'}.get(arch, arch)
    key = platform.system().lower() + '_' + arch
    if key not in DIGESTS:
        raise RuntimeError('Unsupported system. Use x64 or ARM64 Windows, Linux or macOS.')
    return key


def local(path: Path, directory=True):
    """Check existing local paths, including Windows junctions."""
    if not path.is_absolute() or '..' in path.parts or str(path).startswith(('//', '\\\\')):
        return False
    try:
        info = path.lstat()
        if not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode):
            return False
        if not WIN and info.st_uid != os.getuid():
            return False
        if WIN:
            for item in (path, *path.parents):
                if getattr(item.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    return False
        return path.resolve(strict=True) == path
    except (OSError, RuntimeError, ValueError):
        return False


def private_dir(path):
    path.mkdir(mode=0o700, exist_ok=True)
    if not local(path):
        raise RuntimeError('Use a private local directory without links for Agents Office.')
    if not WIN:
        path.chmod(0o700)
    return path


def save(path, value):
    """Replace a user-only file atomically, also on Windows."""
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(value.encode('utf-8'))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def sources(home, codex):
    paths = {
        'codex': [codex / 'sessions', codex / 'archived_sessions'],
        'antigravity': [home / '.gemini' / 'antigravity'],
        'antigravity-cli': [home / '.gemini' / 'antigravity-cli']
    }
    return {k:dirs for k,paths_for_agent in paths.items()
            if (dirs := [p for p in paths_for_agent if local(p)])}


def download(name, dst):
    request = Request(f'{RELEASE}/{name}', headers={'User-Agent':'Agents-Office'})
    with urlopen(request, timeout=45) as response, dst.open('xb') as stream:
        while block := response.read(1024 * 1024):
            if stream.tell() + len(block) > 192*1024*1024:
                raise RuntimeError('Unexpected download size.')
            stream.write(block)


def checksum(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def executable(root):
    key = target()
    ext = 'zip' if WIN else 'tar.gz'
    name = f'agentsview_{VERSION}_{key}.{ext}'
    directory = private_dir(root / 'bin')
    member = 'agentsview.exe' if WIN else 'agentsview'
    binary = directory / (VERSION + '-' + member)
    marker = directory / (binary.name + '.sha256')
    if local(binary, False) and local(marker, False) and checksum(binary) == marker.read_text('ascii'):
        return binary
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        archive = Path(tmp) / name
        # A pinned release archive can be staged here for offline installations.
        cached = directory / name
        if local(cached, False):
            archive = cached
        else:
            download(name, archive)
        if checksum(archive) != DIGESTS[key]:
            raise RuntimeError('AgentsView archive checksum mismatch. Nothing was executed.')
        dest = Path(tmp) / member
        with dest.open('xb') as out:
            if WIN:
                with zipfile.ZipFile(archive) as package, package.open(member) as src:
                    shutil.copyfileobj(src, out)
            else:
                with tarfile.open(archive,'r:gz') as package:
                    info = package.getmember(member)
                    if not info.isfile():
                        raise RuntimeError('Invalid archive member.')
                    with package.extractfile(info) as src:
                        shutil.copyfileobj(src, out)
        dest.chmod(0o700)
        digest = checksum(dest)
        os.replace(dest,binary)
        save(marker,digest)
    return binary


def environment(index):
    # Leave credentials and remote/DB overrides out of the child environment.
    allow = {'HOME','PATH','USERPROFILE','HOMEDRIVE','HOMEPATH','LOCALAPPDATA',
             'APPDATA','SYSTEMROOT','WINDIR','TEMP','TMP','TMPDIR','LANG','LC_ALL',
             'USER','USERNAME','COMSPEC','PATHEXT'}
    env = {k:v for k,v in os.environ.items() if k.upper() in allow}
    env.update(AGENTSVIEW_DATA_DIR=str(index), AGENTSVIEW_DISABLE_TELEMETRY='1',
               AGENTSVIEW_DISABLE_UPDATE_CHECK='1', DO_NOT_TRACK='1', GOMAXPROCS='3')
    return env


def launch(root, folders):
    binary = executable(root)
    data = private_dir(root / 'index')
    env = environment(data)
    result = subprocess.run([str(binary),'source','list','--json'], env=env, cwd=data,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30,
                            creationflags=NO_WINDOW, check=True)
    types = {a['type'] for a in json.loads(result.stdout)['agents'] if not a['import_only']}
    if not folders or not set(folders).issubset(types) or not set(folders) <= {'codex','antigravity','antigravity-cli'}:
        raise RuntimeError('Unexpected local source list.')
    content = ['host = "127.0.0.1"', 'require_auth = true',
               'auth_token = '+json.dumps(secrets.token_hex(32)),
               'disable_update_check = true', 'resolve_push_links = false',
               'disabled_agents = '+json.dumps(sorted(types-set(folders)))]
    for source, dirs in folders.items():
        content += ['', f'[agents.{source}]', 'dirs = '+json.dumps(list(map(str,dirs)),ensure_ascii=False)]
    save(data/'config.toml','\n'.join(content)+'\n')
    return subprocess.Popen([str(binary),'serve','--no-browser','--host','127.0.0.1',
                             '--port','0','--require-auth','--no-update-check'],
                            cwd=data, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)


def stop(child):
    if child and child.poll() is None:
        child.terminate()
        try:
            child.wait(8)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(5)
