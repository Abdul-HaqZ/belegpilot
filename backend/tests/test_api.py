from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
SAMPLE = (DATA / "samples" / "sample-06.txt").read_text(encoding="utf-8")  # planted gross error


def test_health_and_samples(client):
    assert client.get("/api/health").json()["status"] == "ok"
    samples = client.get("/api/samples").json()
    assert len(samples) == 16
    assert all(s["synthetic"] for s in samples)


def test_create_review_correct_approve_flow(client):
    created = client.post("/api/invoices", json={
        "text": SAMPLE, "source_name": "sample-06.txt", "synthetic": True})
    assert created.status_code == 201
    invoice = created.json()
    assert invoice["status"] == "needs_review"
    assert any(i["code"] == "gross_mismatch" for i in invoice["issues"])
    invoice_id = invoice["id"]

    gross = invoice["fields"]["gross_amount"]["value"]
    fixed = client.patch(f"/api/invoices/{invoice_id}/fields", json={
        "field": "gross_amount", "value": round(gross - 25.00, 2)})
    assert fixed.status_code == 200
    assert fixed.json()["issues"] == []
    assert fixed.json()["status"] == "ready"
    assert fixed.json()["fields"]["gross_amount"]["method"] == "human"

    approved = client.post(f"/api/invoices/{invoice_id}/approve")
    assert approved.json()["status"] == "approved"

    audit = client.get("/api/audit", params={"invoice_id": invoice_id}).json()
    actions = [a["action"] for a in audit]
    assert "field_corrected" in actions and "approved" in actions


def test_exports_and_privacy_view(client):
    invoice_id = client.post("/api/invoices", json={
        "text": SAMPLE, "source_name": "sample-06.txt",
        "synthetic": True}).json()["id"]

    exported = client.get(f"/api/invoices/{invoice_id}/export.json").json()
    assert exported["fields"]["invoice_number"] == "RE26-0311"
    assert "NOT certified" in exported["_notice"]

    xml = client.get(f"/api/invoices/{invoice_id}/export.xml")
    assert xml.status_code == 200
    assert "NOT certified XRechnung" in xml.text

    private = client.get(f"/api/invoices/{invoice_id}",
                         params={"privacy": True}).json()
    assert "Elektro Voltmann" not in str(private)


def test_upload_txt_and_pdf_rejected_honestly(client):
    ok = client.post("/api/invoices/upload", files={
        "file": ("rechnung.txt", SAMPLE.encode(), "text/plain")})
    assert ok.status_code == 201

    pdf = client.post("/api/invoices/upload", files={
        "file": ("rechnung.pdf", b"%PDF-1.7 fake", "application/pdf")})
    assert pdf.status_code == 415
    assert "not wired" in pdf.json()["detail"]


def test_unknown_invoice_and_field(client):
    assert client.get("/api/invoices/9999").status_code == 404
    invoice_id = client.post("/api/invoices", json={
        "text": SAMPLE, "source_name": "x"}).json()["id"]
    bad = client.patch(f"/api/invoices/{invoice_id}/fields",
                       json={"field": "not_a_field", "value": 1})
    assert bad.status_code == 422
