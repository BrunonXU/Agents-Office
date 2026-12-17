"""Exercise the launcher, indexer and optional browser with fictional local data."""
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from fixture import seed, seed_team


ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "scripts" / "office.py"
ASSETS = ROOT / "assets" / "office"
LOOPBACK = "127.0.0.1"


class SmokeFailure(Exception):
    """Only fixed diagnostics and status codes are safe to put in a CI log."""


def require(condition, message):
    if not condition:
        raise SmokeFailure(message)


def profile(home):
    env = os.environ.copy()
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"),
               PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    if os.name == "nt":
        env.update(HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):])
    for key in ("APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
        folder = home / key
        folder.mkdir()
        env[key] = str(folder)
    return env


def cli(env, *args):
    result = subprocess.run(
        [sys.executable, str(LAUNCHER), *args], cwd=ROOT, env=env, timeout=180,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    require(result.returncode == 0, f"Launcher {args[0]} exited with code {result.returncode}")
    require(b"/enter/" not in result.stdout + result.stderr, "Launcher disclosed an access URL")


def request(port, path, *, cookie=None, payload=None, expected=200, timeout=10):
    # A direct loopback connection bypasses proxies and never follows redirects.
    conn = HTTPConnection(LOOPBACK, port, timeout=timeout)
    headers = {}
    if cookie:
        headers["Cookie"] = cookie
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        headers["Origin"] = f"http://{LOOPBACK}:{port}"
        body = json.dumps(payload).encode("utf-8")
    try:
        conn.request("POST" if body else "GET", path, body, headers)
        response = conn.getresponse()
        require(response.status == expected, f"Expected HTTP {expected}, received {response.status}")
        return response.headers, response.read()
    finally:
        conn.close()


def sign_in(state):
    port = state["port"]
    _, body = request(port, "/ping")
    require(json.loads(body).get("office") == state["ident"], "Wrong office instance")
    for path in ("/office/", "/office/data.json", "/office/hidden.json", "/office/app.js"):
        request(port, path, expected=403)
    headers, _ = request(port, "/enter/" + state["secret"], expected=303)
    require(headers.get("Location") == "/office/", "Entry did not redirect to the clean office URL")
    cookies = SimpleCookie(headers.get("Set-Cookie", ""))
    require(len(cookies) == 1, "Expected a single office cookie")
    key, value = next(iter(cookies.items()))
    require(value.value and value["httponly"] and value["samesite"].lower() == "strict"
            and value["path"] == "/office", "Missing or unsafe office cookie")
    return f"{key}={value.value}"


def render(home, state, session_id, lead, member):
    print("Rendering both teams in headless Chrome", flush=True)
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if os.name == "nt":
        for folder in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            if folder in os.environ:
                path = Path(os.environ[folder]) / "Google/Chrome/Application/chrome.exe"
                if path.is_file():
                    chrome = str(path)
                    break
    require(chrome, "Install Chrome to run the browser check")
    result = subprocess.run([
        chrome, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
        "--disable-background-networking", "--window-size=1440,920", "--virtual-time-budget=4000",
        "--user-data-dir=" + str(home / "browser"), "--dump-dom",
        f"http://{LOOPBACK}:{state['port']}/enter/{state['secret']}",
    ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
    require(result.returncode == 0, "Chrome did not exit cleanly")
    dom = result.stdout.decode("utf-8", "replace")
    codex, _, agy = dom.partition('data-zone="antigravity"')
    require(f'data-root="{session_id}"' in codex, "Codex team not rendered in its section")
    team = agy.partition(f'data-root="{lead}"')[2].partition("</article>")[0]
    require(f'data-id="{member}"' in team, "Antigravity team did not render its child")


def exercise(state, session_id, lead, member):
    port = state["port"]
    print("Checking access control and local assets", flush=True)
    cookie = sign_in(state)
    for name in ("index.html", "style.css", "app.js", "pixels.js", "room.js"):
        path = "/office/" + ("" if name == "index.html" else name)
        headers, body = request(port, path, cookie=cookie)
        require(body == (ASSETS / name).read_bytes(), f"Wrong content for {name}")
        require("no-store" in headers.get("Cache-Control", ""), "Missing cache protection")

    def api(path, payload=None, timeout=10):
        headers, body = request(port, "/office/" + path, cookie=cookie,
                                payload=payload, timeout=timeout)
        require(headers.get_content_type() == "application/json", "Expected JSON")
        return json.loads(body)

    print("Waiting for the real indexer to discover the fixture", flush=True)
    deadline = time.monotonic() + 90
    while (remaining := deadline - time.monotonic()) > 0:
        nodes = api("data.json", timeout=remaining)["nodes"]
        index = {n["id"]: n for n in nodes}
        expected = {session_id, lead, member}
        require(index.keys() <= expected, "Unexpected session in isolated profile")
        if index.keys() == expected:
            require(index[member]["parentId"] == lead, "Incorrect Antigravity parent")
            break
        time.sleep(max(0, min(1, deadline - time.monotonic())))
    else:
        raise SmokeFailure("Fixture not indexed within 90 seconds")

    print("Checking empty quotas and hide/restore", flush=True)
    for agent in ("codex", "antigravity"):
        require(api(f"quota/{agent}.json") == {}, "Unexpected quota in isolated profile")
    change = {"id": session_id, "hidden": True}
    request(port, "/office/hidden.json", payload=change, expected=403)
    require(api("hidden.json")["hidden"] == [], "Hidden list should start empty")
    for hidden in (True, False):
        expected = [session_id] if hidden else []
        changed = api("hidden.json", {"id": session_id, "hidden": hidden})
        require(changed["hidden"] == expected, "Visibility change failed")
        require(api("hidden.json")["hidden"] == expected, "Visibility readback failed")


def main():
    with TemporaryDirectory(prefix="Agents Office 示例 ") as tmp:
        home = Path(tmp).resolve()
        env = profile(home)
        session_id = seed(home)
        lead, member = seed_team(home)
        root = home / ".agents-office"
        live = root / "live.json"
        # The normal CI path always downloads the release. A local Linux run
        # can stage the official archive, still verified by the launcher.
        archive = os.environ.get("OFFICE_TEST_ARCHIVE")
        if archive and sys.platform == "linux":
            bucket = root / "bin"
            bucket.mkdir(parents=True)
            shutil.copyfile(archive, bucket / "agentsview_0.52.0_linux_amd64.tar.gz")

        print("Starting Agents Office in an isolated profile", flush=True)
        state = None
        try:
            cli(env, "start", "--no-open", "--port", "0")
            state = json.loads(live.read_text(encoding="utf-8"))
            require(type(state["port"]) is int and 0 < state["port"] < 65536 and
                    all(isinstance(state[k], str) and state[k] for k in ("secret", "ident")),
                    "Invalid launcher state")
            exercise(state, session_id, lead, member)
            if "--browser" in sys.argv:
                render(home, state, session_id, lead, member)
            print("Checking reuse of the running instance", flush=True)
            cli(env, "start", "--no-open")
            again = json.loads(live.read_text(encoding="utf-8"))
            require(again["port"] == state["port"] and again["ident"] == state["ident"],
                    "Second start did not reuse the same instance")
        finally:
            if live.exists() or state is not None:
                print("Stopping the isolated instance", flush=True)
                cli(env, "stop")
        require(not live.exists(), "State file remains after shutdown")
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                with socket.create_connection((LOOPBACK, state["port"]), timeout=1):
                    time.sleep(0.2)
            except OSError:
                break
        else:
            raise SmokeFailure("Office is still listening after stop")
    print("Agents Office smoke test passed")


if __name__ == "__main__":
    try:
        main()
    except SmokeFailure as exc:
        sys.exit(str(exc))
    except Exception as exc:
        # Exception messages from HTTP clients can contain the sign-in path.
        sys.exit(f"Smoke test failed ({type(exc).__name__})")
