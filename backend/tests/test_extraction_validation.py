import json
from pathlib import Path

from app.domain import ExtractionResult, FieldValue
from app.extraction import DeterministicExtractor, OllamaExtractor
from app.validation import status_for, validate

DATA = Path(__file__).resolve().parent.parent / "data"
GOLD = json.loads((DATA / "gold.json").read_text(encoding="utf-8"))


def extract(filename):
    text = (DATA / "samples" / filename).read_text(encoding="utf-8")
    return DeterministicExtractor().extract(text)


def test_all_gold_fields_extracted():
    for entry in GOLD:
        result = extract(entry["file"])
        for name, want in entry["fields"].items():
            if name == "line_item_count":
                assert len(result.line_items) == want, entry["file"]
            elif isinstance(want, (int, float)):
                assert abs(result.value(name) - want) < 0.005, (entry["file"], name)
            else:
                assert result.value(name) == want, (entry["file"], name)


def test_planted_errors_are_caught_and_clean_invoices_pass():
    for entry in GOLD:
        codes = [i.code for i in validate(extract(entry["file"]))]
        assert codes == entry["expected_issue_codes"], entry["file"]


def test_confidence_and_source_snippets_present():
    result = extract("sample-01.txt")
    fv = result.fields["invoice_number"]
    assert fv.value == "RE-2026-0101"
    assert fv.confidence >= 0.9
    assert "Rechnungsnummer" in fv.source


def test_due_date_inferred_from_payment_terms():
    result = extract("sample-01.txt")  # Zahlungsziel 14 Tage, explicit due too
    assert result.value("due_date") == "2026-01-26"


def test_missing_fields_route_to_review():
    result = ExtractionResult(fields={"supplier_name": FieldValue("X GmbH", 0.9)})
    issues = validate(result)
    assert any(i.code == "missing_field" for i in issues)
    assert status_for(issues) == "needs_review"


def test_ollama_fallback_when_server_unreachable():
    def boom(*args, **kwargs):
        raise ConnectionError("no server")

    extractor = OllamaExtractor(model="qwen2.5", opener=boom)
    text = (DATA / "samples" / "sample-01.txt").read_text(encoding="utf-8")
    result = extractor.extract(text)
    assert result.value("invoice_number") == "RE-2026-0101"  # deterministic result


def test_ollama_merges_only_missing_or_low_confidence():
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"response": json.dumps({
                "invoice_number": "WRONG-999",
                "customer_name": "LLM Kunde GmbH",
            })}).encode()

    extractor = OllamaExtractor(model="qwen2.5",
                                opener=lambda *a, **k: FakeResponse())
    text = "Müller GmbH\nTorstraße 1\n10119 Berlin\nRechnungsnummer: RE-1\n"
    result = extractor.extract(text)
    assert result.value("invoice_number") == "RE-1"       # deterministic wins
    assert result.value("customer_name") == "LLM Kunde GmbH"  # gap filled
    assert result.fields["customer_name"].method == "llm"
