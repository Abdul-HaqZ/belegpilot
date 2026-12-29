#!/usr/bin/env python3
"""BelegPilot evaluation harness.

Measures, on the labelled synthetic gold set (backend/data/gold.json):
  * field-level exact-match accuracy, per field and overall
  * document exact-match rate (all fields correct)
  * line-item count accuracy
  * validation catch rate on the 4 planted errors + false positives
  * the same extraction metrics on a NOISE-DEGRADED variant of each
    invoice (umlauts transliterated, € signs dropped, label casing and
    spacing mangled — an OCR-ish stress test), so the numbers are not
    just "100% on data the parser was built against".

Honesty note: the gold set is synthetic and its layouts informed the
parser. Clean-set numbers are therefore an upper bound / regression
gate, not a real-world accuracy claim. The noisy set and the failure
examples are the more interesting signal. Next step is a held-out set
of real (consented, anonymised) invoices — see README roadmap.

Run:  python3 eval/run_eval.py     (from repo root, backend deps installed)
Writes eval/results.json and eval/REPORT.md with the measured numbers.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.extraction import DeterministicExtractor  # noqa: E402
from app.validation import validate  # noqa: E402

DATA = ROOT / "backend" / "data"
FIELDS = [
    "supplier_name", "supplier_address", "customer_name", "invoice_number",
    "invoice_date", "due_date", "iban", "discount_amount", "net_amount",
    "vat_rate", "vat_amount", "gross_amount",
]


def degrade(text: str) -> str:
    """Deterministic OCR-ish noise. Gold values stay the printed truth,
    except supplier/customer names lose umlauts in the text, so name
    fields are expected to mismatch — that is the point of measuring."""
    out = text
    for a, b in [("ä", "ae"), ("ö", "oe"), ("ü", "ue"),
                 ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")]:
        out = out.replace(a, b)
    out = out.replace(" €", "").replace("€", "")
    out = re.sub(r"MwSt\.", "MWST", out)
    out = re.sub(r"[ ]{3,}", "  ", out)          # collapse table spacing
    out = out.replace("Rechnungsnummer:", "Rechnungsnummer :")
    out = out.replace("Fälligkeitsdatum:", "Faelligkeitsdatum:")
    return out


def matches(got, want) -> bool:
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        return abs(got - want) < 0.005
    return got == want


def evaluate(transform=lambda t: t) -> dict:
    gold = json.loads((DATA / "gold.json").read_text(encoding="utf-8"))
    extractor = DeterministicExtractor()
    per_field = {name: {"correct": 0, "total": 0} for name in FIELDS}
    doc_exact = 0
    line_count_correct = 0
    failures = []
    started = time.perf_counter()
    for entry in gold:
        text = transform((DATA / "samples" / entry["file"]).read_text(encoding="utf-8"))
        result = extractor.extract(text)
        all_ok = True
        for name in FIELDS:
            want = entry["fields"][name]
            got = result.value(name)
            per_field[name]["total"] += 1
            if matches(got, want):
                per_field[name]["correct"] += 1
            else:
                all_ok = False
                failures.append({"file": entry["file"], "field": name,
                                 "got": got, "want": want})
        if len(result.line_items) == entry["fields"]["line_item_count"]:
            line_count_correct += 1
        else:
            all_ok = False
        doc_exact += int(all_ok)
    elapsed_ms = (time.perf_counter() - started) * 1000
    total_correct = sum(v["correct"] for v in per_field.values())
    total = sum(v["total"] for v in per_field.values())
    return {
        "documents": len(gold),
        "field_accuracy": {
            name: round(v["correct"] / v["total"], 4)
            for name, v in per_field.items()
        },
        "overall_field_accuracy": round(total_correct / total, 4),
        "document_exact_match_rate": round(doc_exact / len(gold), 4),
        "line_item_count_accuracy": round(line_count_correct / len(gold), 4),
        "mean_latency_ms_per_document": round(elapsed_ms / len(gold), 2),
        "failures": failures,
    }


def validation_metrics() -> dict:
    gold = json.loads((DATA / "gold.json").read_text(encoding="utf-8"))
    extractor = DeterministicExtractor()
    planted = [g for g in gold if g["planted_error"]]
    clean = [g for g in gold if not g["planted_error"]]
    caught = 0
    for entry in planted:
        text = (DATA / "samples" / entry["file"]).read_text(encoding="utf-8")
        codes = [i.code for i in validate(extractor.extract(text))]
        caught += int(all(c in codes for c in entry["expected_issue_codes"]))
    false_positives = 0
    for entry in clean:
        text = (DATA / "samples" / entry["file"]).read_text(encoding="utf-8")
        errors = [i for i in validate(extractor.extract(text))
                  if i.severity == "error"]
        false_positives += int(bool(errors))
    return {
        "planted_errors": len(planted),
        "planted_errors_caught": caught,
        "validation_catch_rate": round(caught / len(planted), 4) if planted else None,
        "clean_documents": len(clean),
        "clean_documents_with_false_error": false_positives,
    }


def main() -> None:
    clean = evaluate()
    noisy = evaluate(degrade)
    validation = validation_metrics()
    results = {
        "dataset": "16 synthetic German invoices, 4 layouts, 19%/7% VAT, "
                   "discounts, umlauts; 4 with one planted error each. "
                   "All companies/IBANs fictional.",
        "clean": clean,
        "noisy_ocr_style": noisy,
        "validation": validation,
    }
    (ROOT / "eval" / "results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def pct(x):
        return f"{x * 100:.1f}%"

    lines = [
        "# BelegPilot evaluation report (measured, not claimed)",
        "",
        f"Dataset: {results['dataset']}",
        "",
        "## Clean synthetic set",
        "",
        f"- Overall field exact-match accuracy: **{pct(clean['overall_field_accuracy'])}** "
        f"({clean['documents']} documents x {len(FIELDS)} fields)",
        f"- Document exact-match rate: **{pct(clean['document_exact_match_rate'])}**",
        f"- Line-item count accuracy: **{pct(clean['line_item_count_accuracy'])}**",
        f"- Mean extraction latency: **{clean['mean_latency_ms_per_document']} ms/document** "
        "(deterministic parser, local machine)",
        "",
        "| Field | Accuracy |",
        "|---|---|",
    ]
    for name, acc in clean["field_accuracy"].items():
        lines.append(f"| {name} | {pct(acc)} |")
    lines += [
        "",
        "## Noisy (OCR-style degraded) set",
        "",
        "Same invoices after deterministic degradation: umlauts transliterated, "
        "€ signs removed, label casing/spacing mangled, table columns collapsed.",
        "",
        f"- Overall field exact-match accuracy: **{pct(noisy['overall_field_accuracy'])}**",
        f"- Document exact-match rate: **{pct(noisy['document_exact_match_rate'])}**",
        f"- Line-item count accuracy: **{pct(noisy['line_item_count_accuracy'])}**",
        "",
        "Noisy-set failures (field: got vs want):",
        "",
    ]
    if noisy["failures"]:
        for failure in noisy["failures"]:
            lines.append(f"- `{failure['file']}` {failure['field']}: "
                         f"got `{failure['got']}` want `{failure['want']}`")
    else:
        lines.append("- none")
    lines += [
        "",
        "## Validation engine",
        "",
        f"- Planted errors caught: **{validation['planted_errors_caught']}/"
        f"{validation['planted_errors']}** ({pct(validation['validation_catch_rate'])}) "
        "— wrong gross, wrong VAT, invalid IBAN checksum, line-sum mismatch",
        f"- Clean documents with a false error: "
        f"**{validation['clean_documents_with_false_error']}/{validation['clean_documents']}**",
        "",
        "## Honest interpretation",
        "",
        "The clean set's layouts informed the parser, so clean accuracy is an "
        "upper bound and a regression gate — not a real-world claim. The noisy "
        "set shows where the deterministic approach breaks (name transliteration, "
        "collapsed table spacing). The next evaluation step is a held-out set of "
        "real, consented, anonymised invoices the parser has never seen; until "
        "then, no production accuracy number is claimed anywhere.",
        "",
    ]
    (ROOT / "eval" / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "clean_overall": clean["overall_field_accuracy"],
        "noisy_overall": noisy["overall_field_accuracy"],
        "validation": validation,
    }, indent=2))
    print("Wrote eval/results.json and eval/REPORT.md")


if __name__ == "__main__":
    main()
