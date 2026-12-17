from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from .config import Config
from .service import Monitor




ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"



def create_app(config=None, monitor=None):
    # собираем приложение; monitor можно передать свой
    
    if config is None:
        config = Config.load(ROOT / "configs" / "sites.json")

    if monitor is None:
        monitor = Monitor(config)
        monitor.sync_from_config()

    app = FastAPI(title="HealthDash")

    
    # css/js лежат в web/static
    app.mount("/static", StaticFiles(directory=str(WEB / "static")), name="static")


    @app.get("/")
    def index():
        # главная страница
        return FileResponse(WEB / "templates" / "index.html")

    @app.get("/api/health")
    def health():
        return {"ok": True, "version": "0.1.0"}

    @app.get("/api/dashboard")
    def dashboard():
        return monitor.dashboard()

    @app.get("/api/graphs")
    def graphs():
        return monitor.graphs()

    @app.post("/api/check-now")
    def check_now():
        results = monitor.check_all()
        return {
            "ok": True,
            "checked": len(results),
            "dashboard": monitor.dashboard(),
        }


    @app.post("/api/sites")
    async def add_site(request: Request):
        try:
            data = await request.json()

        except Exception:
            data = {}  # пустое тело / не json

        if not isinstance(data, dict):
            
            data = {}
        name = str(data.get("name") or "").strip()
        url = str(data.get("url") or "").strip()
        
        try:
            site = monitor.add_site(name, url)
            _, result, _ = monitor.check_one(site.id)
        
        except ValueError as e:
            # тот же формат что был на flask - фронт читает data.error
            return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
        
        except Exception as e:
            return JSONResponse(
                {"ok": False, "error": "ошибка проверки: " + str(e)},
                status_code=502,
            )

        return {
            "ok": True,
            "site": {
                "id": site.id,
                "name": site.name,
                "url": site.url,
                "status": result.status.value,
                "latency_ms": result.latency_ms,
                "http_code": result.http_code,
            },
            "dashboard": monitor.dashboard(),
        }

    @app.delete("/api/sites/{site_id}")
    def delete_site(site_id: int):
        try:
            monitor.remove_site(site_id)
        
        except KeyError:
            return JSONResponse({"ok": False, "error": "сайт не найден"}, status_code=404)
        
        return {"ok": True, "dashboard": monitor.dashboard()}

    return app


def run_server(host="0.0.0.0", port=8080, config=None):
    # обычный запуск через uvicorn
    app = create_app(config=config)
    uvicorn.run(app, host=host, port=port, log_level="info")
