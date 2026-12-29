from app.export import DRAFT_NOTICE, export_json, export_xml_draft
from app.privacy import mask_iban, pseudonymise_invoice, pseudonymise_text

INVOICE = {
    "id": 1, "source_name": "sample-01.txt", "synthetic": True,
    "status": "ready", "raw_text": "Müller GmbH\nrechnung@mueller-beispiel.de",
    "fields": {
        "supplier_name": {"value": "Müller GmbH", "confidence": 0.92,
                          "source": "Müller GmbH", "method": "header"},
        "customer_name": {"value": "Kanzlei Beispiel", "confidence": 0.95,
                          "source": "Kunde: Kanzlei Beispiel", "method": "label-regex"},
        "supplier_address": {"value": "Torstraße 140, 10119 Berlin",
                             "confidence": 0.88, "source": "x", "method": "header"},
        "invoice_number": {"value": "RE-1", "confidence": 0.97,
                           "source": "x", "method": "label-regex"},
        "iban": {"value": "DE89370400440532013000", "confidence": 0.97,
                 "source": "x", "method": "label-regex"},
        "net_amount": {"value": 100.0, "confidence": 0.96, "source": "x", "method": "label-regex"},
        "vat_rate": {"value": 19.0, "confidence": 0.97, "source": "x", "method": "label-regex"},
        "vat_amount": {"value": 19.0, "confidence": 0.96, "source": "x", "method": "label-regex"},
        "gross_amount": {"value": 119.0, "confidence": 0.96, "source": "x", "method": "label-regex"},
        "discount_amount": {"value": 0.0, "confidence": 0.7, "source": "", "method": "inferred"},
    },
    "line_items": [{"description": "Beratung <Test>", "quantity": 1,
                    "unit_price": 100.0, "line_total": 100.0, "source": "x"}],
    "issues": [],
}


def test_json_export_shape_and_notice():
    data = export_json(INVOICE)
    assert data["fields"]["gross_amount"] == 119.0
    assert data["synthetic_demo_data"] is True
    assert "NOT certified" in data["_notice"]


def test_xml_export_is_labelled_draft_and_escaped():
    xml = export_xml_draft(INVOICE)
    assert DRAFT_NOTICE in xml
    assert "<PayableAmount>119.00</PayableAmount>" in xml
    assert "Beratung &lt;Test&gt;" in xml  # XML-escaped


def test_mask_iban_keeps_only_edges():
    masked = mask_iban("DE89370400440532013000")
    assert masked.startswith("DE89")
    assert masked.endswith("30 00")
    assert "37040044" not in masked


def test_pseudonymise_invoice_hides_pii():
    data = pseudonymise_invoice(INVOICE)
    assert "Müller" not in str(data)
    assert "Kanzlei Beispiel" not in str(data)
    assert "mueller-beispiel.de" not in data["raw_text"]
    assert data["fields"]["invoice_number"]["value"] == "RE-1"  # non-PII kept


def test_pseudonymise_text_tokens_are_stable():
    a = pseudonymise_text("Mail an a@beispiel.de", [])
    b = pseudonymise_text("Mail an a@beispiel.de", [])
    assert a == b and "a@beispiel.de" not in a
