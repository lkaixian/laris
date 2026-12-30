"""The home page a business makes for its own server (LARIS Enterprise): a folder of its files, served at /site/. docs/ENTERPRISE.md, "Your own home page".
Turned on and filled only on that computer (`site on`), never through LARIS itself: SITE_DIR is the folder, SITE_PHP a php-cgi program for .php pages.
Everything here answers with a sandbox: a page with a mistake or a stranger's script in it has no way to a LARIS sign-in, which lives at the same address."""
import asyncio
import logging
import os
import subprocess
import tempfile
from email.parser import BytesHeaderParser
from pathlib import Path
from urllib.parse import unquote_plus

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from . import auth, own
from .api.deps import throttle

log = logging.getLogger("laris")
SANDBOX = "sandbox allow-scripts allow-forms allow-modals allow-downloads allow-popups allow-popups-to-escape-sandbox allow-top-navigation-by-user-activation; frame-ancestors 'none'; object-src 'none'"
KINDS = {"html": "text/html; charset=utf-8", "htm": "text/html; charset=utf-8", "css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8", "mjs": "text/javascript; charset=utf-8",
         "xml": "application/xml", "json": "application/json", "txt": "text/plain; charset=utf-8", "csv": "text/csv; charset=utf-8", "webmanifest": "application/manifest+json",
         "svg": "image/svg+xml", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp", "avif": "image/avif", "ico": "image/x-icon",
         "woff": "font/woff", "woff2": "font/woff2", "pdf": "application/pdf", "mp4": "video/mp4", "webm": "video/webm"}
BODY = 1_000_000
RUNNING = asyncio.Semaphore(4)  # php programs at once; the rest wait their turn without holding up LARIS
r = APIRouter()


def folder() -> Path | None:
    p = os.environ.get("SITE_DIR", "").strip()
    return Path(p).resolve() if p and own.own() and Path(p).is_dir() else None


def find(root: Path, path: str) -> Path | None:
    """The file for an address, or None: only inside the folder, only the kinds above, nothing that starts with a dot."""
    parts = path.split("/")
    if any(x.startswith(".") or "\\" in x or ":" in x or "\0" in x for x in parts):
        return None
    p = root.joinpath(*[x for x in parts if x])
    php = os.environ.get("SITE_PHP")
    if p.is_dir():
        p = next((p / n for n in (*(["index.php"] if php else []), "index.html", "index.htm") if (p / n).is_file()), p)
    p = p.resolve()
    kind = p.suffix[1:].lower()
    return p if p.is_file() and p.is_relative_to(root) and (kind in KINDS or (kind == "php" and php)) else None


def ini(root: Path) -> str:
    """The folder with our settings for php, read after its own php.ini: a page reaches its own files, not LARIS's passwords or database, and starts no programs.
    A file and not -d on the command line: php-cgi ignores its command line when an address ends in ?- something."""
    tmp = Path(tempfile.gettempdir()).resolve() / f"laris-site-{os.getpid()}"
    (tmp / "ini").mkdir(parents=True, exist_ok=True)
    (tmp / "work").mkdir(exist_ok=True)
    work = (tmp / "work").as_posix()
    rules = {"open_basedir": f"{root.as_posix()}/{os.pathsep}{work}/", "disable_functions": "exec,shell_exec,system,passthru,popen,proc_open,pcntl_exec,putenv,dl,symlink,link,mail,phpinfo",
             "disable_classes": "COM", "sys_temp_dir": work, "session.save_path": work, "session.cookie_httponly": "1", "file_uploads": "0", "allow_url_include": "0", "enable_dl": "0", "ffi.enable": "0",
             "display_errors": "0", "log_errors": "1", "error_log": "", "expose_php": "0", "max_execution_time": "15", "memory_limit": "64M", "cgi.fix_pathinfo": "0"}
    (tmp / "ini" / "laris.ini").write_text("".join(f'{k}="{v}"\n' for k, v in rules.items()), encoding="utf-8")
    return str(tmp / "ini")


def php(file: Path, root: Path, q: dict, body: bytes) -> tuple[int, list[tuple[str, str]], bytes]:
    """One run of php-cgi: (status, headers, page). It gets none of LARIS's settings."""
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "PATH") if k in os.environ} | q
    env |= {"GATEWAY_INTERFACE": "CGI/1.1", "REDIRECT_STATUS": "200", "SCRIPT_FILENAME": str(file), "DOCUMENT_ROOT": str(root), "SCRIPT_NAME": f"/site/{file.relative_to(root).as_posix()}",
            "CONTENT_LENGTH": str(len(body)), "PHP_INI_SCAN_DIR": os.pathsep + ini(root)}
    try:
        p = subprocess.run([os.environ["SITE_PHP"]], input=body, capture_output=True, env=env, cwd=file.parent, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "This page took too long.") from None
    except OSError:
        raise HTTPException(503, "PHP does not start on this server.") from None
    if p.stderr.strip():
        log.warning("home page: %s: %s", file.name, p.stderr.decode("utf-8", "replace").strip()[:500])
    head, gap, page = min((p.stdout.partition(x) for x in (b"\r\n\r\n", b"\n\n")), key=lambda x: len(x[0]))
    if not gap:
        raise HTTPException(502, "This page has a mistake in it.")
    got = BytesHeaderParser().parsebytes(head + b"\n\n")
    status = got.get("Status", "")[:3]
    keep = [(k, v) for k, v in got.items() if k.lower() in ("content-type", "location", "set-cookie", "cache-control", "content-disposition", "content-language", "last-modified", "expires")]
    return int(status) if status.isdigit() and 200 <= int(status) <= 599 else 302 if "Location" in got else 200, keep, page


@r.get("/site", include_in_schema=False)
def slash():
    return RedirectResponse("/site/")


@r.api_route("/site/{path:path}", methods=["GET", "HEAD", "POST"], include_in_schema=False)
async def page(path: str, request: Request):
    root = folder()
    file = find(root, path) if root else None
    if not file:
        raise HTTPException(404, "Not Found")
    if path and not path.endswith("/") and file.stem == "index" and root.joinpath(path).is_dir():
        return RedirectResponse(f"/site/{path}/")  # without the slash, addresses inside the page would point one folder up
    if file.suffix.lower() != ".php":
        if request.method == "POST":
            raise HTTPException(405, "Method Not Allowed")
        return FileResponse(file, media_type=KINDS[file.suffix[1:].lower()], headers={"Cache-Control": "no-cache"})
    ip, query = auth.client_ip(request), request.url.query
    throttle(f"site:{auth.caller(request)}", 60, 60, "Too many requests. Slow down.")
    if "=" not in query and unquote_plus(query).lstrip().startswith("-"):
        raise HTTPException(400, "Bad Request")
    body = await request.body()
    if len(body) > BODY:
        raise HTTPException(413, "Too large")
    h = request.headers
    q = {"REQUEST_METHOD": request.method, "QUERY_STRING": query, "REQUEST_URI": f"/site/{path}" + (f"?{query}" if query else ""), "SERVER_PROTOCOL": "HTTP/1.1", "SERVER_NAME": request.url.hostname or "localhost",
         "CONTENT_TYPE": h.get("content-type", ""), "REMOTE_ADDR": ip, "HTTP_HOST": h.get("host", ""), "HTTP_COOKIE": h.get("cookie", ""), "HTTP_USER_AGENT": h.get("user-agent", ""),
         "HTTP_ACCEPT_LANGUAGE": h.get("accept-language", ""), "HTTPS": "on" if h.get("x-forwarded-proto", request.url.scheme) == "https" else "off"}
    async with RUNNING:
        status, headers, out = await run_in_threadpool(php, file, root, q, body)
    resp = Response(out, status)
    del resp.headers["content-length"]
    resp.headers["content-length"] = str(len(out))
    for k, v in headers:
        resp.headers.append(k, v)
    return resp


def dress(path: str, h) -> None:
    """Called for every answer under /site/ (src/app.py)."""
    h["Content-Security-Policy"] = SANDBOX
    if path.lower().endswith(".pdf"):
        del h["Content-Security-Policy"]  # browsers do not show a sandboxed PDF, and one has no scripts of this address
    h["Access-Control-Allow-Origin"] = "*"  # to a sandboxed page its own folder is another site: its fonts, modules and XML need this. All of it is public anyway
