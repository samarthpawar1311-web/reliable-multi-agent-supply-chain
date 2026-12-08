import sys
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from backend.main import app  # noqa: E402, F401
except Exception as exc:  # pragma: no cover - diagnostic fallback for serverless cold start
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse

    _err_detail = f"{type(exc).__name__}: {exc}"
    _tb = traceback.format_exc()
    app = FastAPI(title="Startup Diagnostic Fallback")

    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])
    def diagnostic_error(full_path: str = ""):
        return JSONResponse(
            status_code=500,
            content={
                "status": "startup_error",
                "error": _err_detail,
                "traceback": _tb,
                "project_root_exists": PROJECT_ROOT.exists(),
                "frontend_exists": (PROJECT_ROOT / "frontend").exists(),
            },
        )
