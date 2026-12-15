import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

# Uvicorn configures its own `uvicorn`/`uvicorn.access`/`uvicorn.error`
# loggers but leaves the root logger at the Python default (WARNING, no
# handler) — so app-level `logging.getLogger("mradio.*")` calls are
# silently dropped unless we configure this ourselves. `docker logs`
# already captures stderr, so a plain stream handler is all that's needed.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

import asyncio

from .db import close_db, init_db
from .enrichers import shutdown_all as shutdown_enrichers
from .providers import health_retry_loop
from .routers import analytics as analytics_router
from .routers import auth as auth_router
from .routers import codex as codex_router
from .routers import config as config_router
from .routers import enrich as enrich_router
from .routers import favorites as favorites_router
from .routers import grok as grok_router
from .routers import music_link as music_link_router
from .routers import public as public_router
from .routers import settings as settings_router
from .routers import smtp as smtp_router
from .routers import deezer as deezer_router
from .routers import spotify as spotify_router
from .routers import stations as stations_router
from .routers import stream as stream_router
from .routers import users as users_router
from .routers import ws as ws_router
from .users import bootstrap_admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await bootstrap_admin()
    health_task = asyncio.create_task(health_retry_loop())
    yield
    health_task.cancel()
    await shutdown_enrichers()
    await close_db()


app = FastAPI(title="mradio-web", lifespan=lifespan)

app.include_router(auth_router.router)
app.include_router(users_router.router)
app.include_router(stream_router.router)
app.include_router(settings_router.router)
app.include_router(smtp_router.router)
app.include_router(codex_router.router)
app.include_router(grok_router.router)
app.include_router(enrich_router.router)
app.include_router(favorites_router.router)
app.include_router(stations_router.router)
app.include_router(config_router.router)
app.include_router(ws_router.router)
app.include_router(analytics_router.router)
app.include_router(spotify_router.router)
app.include_router(music_link_router.router)
app.include_router(deezer_router.router)
app.include_router(public_router.router)


_SERVICE_CALLBACK_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{service} — mradio web</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; margin: 2rem; text-align: center; color: #333; }
  button { margin-top: 1rem; padding: 0.5rem 1rem; font-size: 1rem; cursor: pointer; }
</style>
</head>
<body>
  <p id="msg">{message}</p>
  <button id="close" type="button" style="display:none">Close this window</button>
  <script>{script}</script>
</body>
</html>"""


class _CacheAwareStaticFiles(StaticFiles):
    """Only files actually under /assets/* are Vite-content-hashed (a new
    build always gets a new filename there) — those are safe to cache
    forever. Everything else served from this mount, including files Vite
    just copies verbatim from public/ (manifest.webmanifest, favicon.svg,
    the PWA icons, apple-touch-icon.png) as well as index.html itself,
    keeps the *same* filename across deploys despite content changing, so
    caching those at all risks a browser holding onto a stale copy
    indefinitely — this bit us twice already: once with index.html
    pointing at a previous deploy's JS/CSS, and once with the PWA install
    prompt quoting a manifest name from before a rename."""

    def file_response(self, full_path, stat_result, scope: Scope, status_code: int = 200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        if "/assets/" in str(full_path).replace("\\", "/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response

    async def get_response(self, path: str, scope: Scope):
        """SPA fallback: serve index.html for any non-asset path that does not
        match a real static file. This lets direct links such as
        /settings?spotify=connected (the Spotify OAuth return URL) load the
        React app instead of a 404."""
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404 and not scope["path"].startswith("/assets/"):
                return FileResponse(
                    STATIC_DIR / "index.html",
                    headers={"Cache-Control": "no-cache"},
                )
            raise




STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.is_dir():
    # A reset-password link clicked from an email is a real GET to this
    # exact path with no matching file — StaticFiles(html=True) only
    # serves index.html for the root path, so without this it 404s.
    # Registered before the "/" mount so it takes priority.
    @app.get("/reset-password", include_in_schema=False)
    async def reset_password_page():
        return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    def _callback_response(service: str, status: str, detail: str) -> HTMLResponse:
        if status == "connected":
            message = f"{service} connected."
            script = """
    (function () {
      var closeBtn = document.getElementById('close');
      closeBtn.onclick = function () { window.close(); };
      window.close();
      setTimeout(function () {
        document.getElementById('msg').textContent += ' Please close this window to return to the player.';
        closeBtn.style.display = 'inline-block';
      }, 400);
    })();
    """
        else:
            message = f"{service} connection failed" + (": " + detail if detail else "") + "."
            script = """
    (function () {
      document.getElementById('close').style.display = 'inline-block';
      document.getElementById('close').onclick = function () { window.close(); };
    })();
    """
        html = (_SERVICE_CALLBACK_HTML
                .replace("{service}", service)
                .replace("{message}", message)
                .replace("{script}", script))
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    # OAuth popups need to close after authorization instead of leaving the
    # user on a settings page inside the popup.
    @app.get("/spotify-callback", include_in_schema=False)
    async def spotify_callback_page(status: str = "connected", detail: str = ""):
        return _callback_response("Spotify", status, detail)

    @app.get("/deezer-callback", include_in_schema=False)
    async def deezer_callback_page(status: str = "connected", detail: str = ""):
        return _callback_response("Deezer", status, detail)

    def _access_origins() -> list[str]:
        """Origins of the ZT/TS addresses (KB section 14), when both are set."""
        urls = [os.environ.get(k, "").strip() for k in ("MRADIO_URL_ZT", "MRADIO_URL_TS")]
        if not all(urls):
            return []
        return [f"{u.scheme}://{u.netloc}" for u in map(urlsplit, urls)]

    # An installed app (PWA) treats any other origin as out of scope: Chrome
    # shows a URL bar whose X returns to the app's start address. Declaring
    # the other ZT/TS address in scope_extensions, confirmed by an association
    # file on that address, keeps both inside the app window.
    @app.get("/manifest.webmanifest", include_in_schema=False)
    async def web_manifest(request: Request):
        manifest = json.loads((STATIC_DIR / "manifest.webmanifest").read_text())
        others = [o for o in _access_origins() if urlsplit(o).netloc != request.headers.get("host")]
        if others:
            manifest["scope_extensions"] = [{"type": "origin", "origin": o} for o in others]
        return JSONResponse(manifest, media_type="application/manifest+json",
                            headers={"Cache-Control": "no-cache"})

    @app.get("/.well-known/web-app-origin-association", include_in_schema=False)
    async def web_app_origin_association():
        # App id = start_url "/" resolved against the origin it was installed from.
        return JSONResponse({f"{o}/": {"scope": "/"} for o in _access_origins()},
                            headers={"Cache-Control": "no-cache"})

    app.mount("/", _CacheAwareStaticFiles(directory=STATIC_DIR, html=True), name="static")
