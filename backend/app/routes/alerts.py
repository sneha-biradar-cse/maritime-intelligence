"""Alerts and delay explanations (the Anomaly Detection module, on real NMPA data)."""
from fastapi import APIRouter
from backend.app.services import delay_alerts as D

router = APIRouter(prefix="/alerts", tags=["Alerts and delay explanations"])


@router.get("/summary")
def summary():
    return D.all_alerts()


@router.get("/waiting")
def waiting():
    return D.waiting_breakdown()
