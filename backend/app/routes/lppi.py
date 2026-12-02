"""Sagar Aankalan cockpit: NMPA's position in the Ministry's Logistics Port Performance Index (LPPI)."""
from fastapi import APIRouter, Query
import pandas as pd
from backend.app.services import lppi_cockpit as L

router = APIRouter(prefix="/lppi", tags=["Sagar Aankalan cockpit"])


@router.get("/summary")
def summary():
    r = L.ranking()
    r = r.astype(object).where(pd.notna(r), None)   # missing values ('not reported') as null, not NaN
    return {"weights": L.weights(), "validation": L.validation(), "official": L.official_view(), "nmpa": L.nmpa_position(),
            "groups": r.to_dict(orient="records"), "this_year": L.this_year(), "turnaround_needed": L.turnaround_needed(),
            "labels": L.LABELS, "source": L.SOURCE_LPPI}


@router.get("/what-if")
def what_if(segment: str = Query(...), turnaround_change_pct: float = 0.0, waiting_change_pct: float = 0.0, output_change_pct: float = 0.0):
    return L.what_if(segment, turnaround_change_pct, waiting_change_pct, output_change_pct)
