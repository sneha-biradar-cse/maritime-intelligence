"""The Chairperson's monthly report (Executive Dashboard), on real data."""
from fastapi import APIRouter
from fastapi.responses import Response
from backend.app.services import chairperson_report as C

router = APIRouter(prefix="/chairperson", tags=["Chairperson's monthly report"])


@router.get("/report", summary="Headline of each subject and the decisions it calls for, from the real-data modules")
def report():
    return C.build()


@router.get("/report.pdf", summary="The Chairperson's monthly report as a PDF")
def report_pdf():
    return Response(C.pdf(), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="NMPA_chairperson_monthly_report.pdf"'})
