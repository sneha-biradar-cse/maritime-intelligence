from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from backend.app.routes import health, vessels, cargo, forecast, trade, anomaly, incentive, twin, copilot, pipeline, executive, routing, lppi, alerts, chairperson
from backend.app.routes import cost

app = FastAPI(
    title="YellowSense Maritime Intelligence API",
    description="AI-Powered Maritime Port Intelligence Platform — Cargo Projection & Predictability Core Engine",
    version="3.1.0",
)

@app.on_event("startup")
def _warm_vessel_intel() -> None:
    """Build the Vessel Intelligence caches in the background so the first
    request to the tab is fast (call stitching + backtests take a few seconds)."""
    import threading
    from backend.app.services import vi_features
    threading.Thread(target=vi_features.warm_up, daemon=True).start()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router,    tags=["Health"])
app.include_router(vessels.router,   prefix="/vessels",   tags=["Vessel Intelligence"])
app.include_router(cargo.router,     prefix="/cargo",     tags=["Cargo Forecasting"])
app.include_router(forecast.router,                        tags=["Intelligence Forecasting Engine"])
app.include_router(trade.router,     prefix="/trade",     tags=["Trade Intelligence"])
app.include_router(anomaly.router,   prefix="/anomaly",   tags=["Anomaly Detection"])
app.include_router(incentive.router, prefix="/incentive", tags=["Incentive Engine"])
from backend.app.routes import auth_routes  # noqa: E402
app.include_router(auth_routes.router, prefix="/auth", tags=["Logins (pilot mode)"])
app.include_router(twin.router,      prefix="/twin",      tags=["Digital Twin"])
app.include_router(copilot.router,   prefix="/copilot",   tags=["AI Copilot"])
app.include_router(pipeline.router,  prefix="/pipeline",  tags=["Data Pipeline"])
app.include_router(executive.router, prefix="/executive", tags=["Executive Dashboard"])
app.include_router(routing.router,                         tags=["Cargo Routing & Facility Intelligence"])
app.include_router(cost.router,      prefix="/cost",      tags=["Cost"])
app.include_router(lppi.router)   # Sagar Aankalan cockpit (prefix /lppi in the router)
app.include_router(alerts.router) # Alerts and delay explanations (prefix /alerts)
app.include_router(chairperson.router)  # Chairperson's monthly report (prefix /chairperson)

# Static JS/HTML dashboard (frontend/index.html, app.js, styles.css) — served
# alongside the API. Streamlit (frontend/app.py) remains the separate primary
# dashboard on port 8501; this exposes a lightweight web UI directly off the
# FastAPI backend on port 8000. Mounted last so it never shadows the API routes above.
BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
ASSETS_DIR = BASE_DIR / "assets"

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

@app.get("/")
def root():
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "YellowSense Maritime Intelligence API v3.1 — Data Grounded ML Engine Running", "modules": 9}
