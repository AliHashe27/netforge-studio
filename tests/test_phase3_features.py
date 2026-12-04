"""
Phase 3 Automated Test Suite:
- GET /landing returns 200 OK with NetForge Studio HTML
- GET /api/export/handoff-bundle returns 200 OK (application/zip) containing
  HLD_LLD_Report.pdf (parseable by pypdf.PdfReader), IP_Addressing_Plan.csv,
  netforge_topology.pkt, and configs/*.cfg
"""

import io
import zipfile

from fastapi.testclient import TestClient
from pypdf import PdfReader

from backend.app.main import app

client = TestClient(app)


def test_landing_page_returns_200_html():
    res = client.get("/landing")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    assert "NetForge Studio" in res.text


def test_export_handoff_bundle_zip_contents():
    res = client.get("/api/export/handoff-bundle")
    assert res.status_code == 200
    assert "application/zip" in res.headers.get("content-type", "")
    assert "netforge_client_handoff.zip" in res.headers.get("content-disposition", "")

    zf = zipfile.ZipFile(io.BytesIO(res.content))
    names = zf.namelist()
    assert "HLD_LLD_Report.pdf" in names
    assert "IP_Addressing_Plan.csv" in names
    assert "netforge_topology.pkt" in names
    cfg_files = [n for n in names if n.startswith("configs/") and n.endswith(".cfg")]
    assert len(cfg_files) >= 1

    pdf_bytes = zf.read("HLD_LLD_Report.pdf")
    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "NetForge" in extracted or "Inventory" in extracted

    csv_text = zf.read("IP_Addressing_Plan.csv").decode("utf-8")
    assert csv_text.startswith("Device,Role,Platform,Type,IP,SubnetMask,Gateway,Group")

    pkt_bytes = zf.read("netforge_topology.pkt")
    assert len(pkt_bytes) > 0
