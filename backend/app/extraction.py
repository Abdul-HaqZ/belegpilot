"""Extraction: deterministic-first, optional local LLM behind an interface.

Why deterministic first? German invoices are highly structured (labels like
"Rechnungsnummer:", "Nettobetrag:", "MwSt. 19%"). Label-anchored parsing
is free, offline, reproducible, and explainable — and its failures are
measurable field by field. The LLM extractor exists for messier layouts;
it only fills fields the deterministic pass missed or scored low, and any
LLM failure falls back silently to the deterministic result. The MVP works
fully with no external API, key, or model server.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import timedelta
from typing import Optional, Protocol

from .domain import FIELD_NAMES, ExtractionResult, FieldValue, LineItem
from .parsing import (
    IBAN_RE, find_money_amounts, last_money_amount, normalise_iban,
    parse_german_date, parse_german_number,
)

COMPANY_SUFFIX_RE = re.compile(r"\b(GmbH|e\.K\.|KG|AG|e\.G\.|OHG|UG)(?:\b|\s|$)")
PLZ_CITY_RE = re.compile(r"^\d{5}\s+\S")
STREET_RE = re.compile(r"(straße|strasse|str\.|weg|allee|platz|gasse|damm|ring)\b", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


class Extractor(Protocol):
    def extract(self, text: str) -> ExtractionResult: ...


def _lines(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.splitlines()]


def _find_line(lines: list[str], pattern: str) -> tuple[Optional[str], Optional[re.Match]]:
    regex = re.compile(pattern, re.IGNORECASE)
    for line in lines:
        match = regex.search(line)
        if match:
            return line.strip(), match
    return None, None


class DeterministicExtractor:
    """Label-anchored regex extraction for German invoice layouts."""

    def extract(self, text: str) -> ExtractionResult:
        lines = _lines(text)
        fields: dict[str, FieldValue] = {name: FieldValue() for name in FIELD_NAMES}
        self._supplier(lines, fields)
        self._customer(lines, fields)
        self._invoice_number(lines, fields)
        self._dates(lines, fields)
        self._payment_terms(lines, fields)
        self._iban(lines, fields)
        self._totals(lines, fields)
        items = self._line_items(lines)
        return ExtractionResult(fields=fields, line_items=items)

    # -- header ---------------------------------------------------------
    def _supplier(self, lines, fields):
        content = [ln.strip() for ln in lines if ln.strip()
                   and "SYNTHETISCHE" not in ln.upper()]
        if not content:
            return
        name = content[0]
        address_parts = []
        for line in content[1:5]:
            if "·" in line:  # "Straße 1 · 10115 Berlin" on one line
                address_parts = [p.strip() for p in line.split("·")]
                break
            if PLZ_CITY_RE.match(line):
                address_parts.append(line)
                break
            if STREET_RE.search(line) or re.search(r"\d+\s*$", line):
                # Street line directly under the supplier name, e.g.
                # "Güterbahnhof 12" (no -straße/-weg suffix).
                address_parts.append(line)
        if COMPANY_SUFFIX_RE.search(name):
            conf = 0.92
        elif address_parts:
            conf = 0.86  # header position + address block is strong evidence
        else:
            conf = 0.72
        fields["supplier_name"] = FieldValue(name, conf, name, "header")
        if address_parts:
            fields["supplier_address"] = FieldValue(
                ", ".join(address_parts), 0.88, " / ".join(address_parts), "header")

    def _customer(self, lines, fields):
        line, match = _find_line(lines, r"(?:Rechnung an|Kunde|Empfänger)\s*:\s*(.+)$")
        if match:
            fields["customer_name"] = FieldValue(
                match.group(1).strip(), 0.95, line, "label-regex")

    def _invoice_number(self, lines, fields):
        patterns = [
            r"Rechnungsnummer\s*:\s*(\S+)",
            r"Rechnungs-Nr\.\s*:\s*(\S+)",
            r"Rechnung Nr\.\s*(\S+)",
            r"Invoice (?:No\.?|Number)\s*:\s*(\S+)",
        ]
        for pattern in patterns:
            line, match = _find_line(lines, pattern)
            if match:
                fields["invoice_number"] = FieldValue(
                    match.group(1).strip(".,"), 0.97, line, "label-regex")
                return

    def _dates(self, lines, fields):
        line, _ = _find_line(lines, r"Rechnungsdatum\s*:")
        if line and parse_german_date(line):
            fields["invoice_date"] = FieldValue(
                parse_german_date(line).isoformat(), 0.97, line, "label-regex")
        else:
            # "Rechnung Nr. X vom 10.03.2026" or a bare "Datum:" label.
            for pattern in (r"Rechnung Nr\..*vom\s", r"^Datum\s*:"):
                line, _ = _find_line(lines, pattern)
                if line and parse_german_date(line):
                    fields["invoice_date"] = FieldValue(
                        parse_german_date(line).isoformat(), 0.90, line, "label-regex")
                    break
        for pattern in (r"F(?:ä|ae)lligkeitsdatum\s*:", r"F(?:ä|ae)llig am\s*:",
                        r"Zahlbar bis\s*:"):
            line, _ = _find_line(lines, pattern)
            if line and parse_german_date(line):
                fields["due_date"] = FieldValue(
                    parse_german_date(line).isoformat(), 0.97, line, "label-regex")
                return
        # No explicit due date: infer from "Zahlungsziel: 14 Tage".
        line, match = _find_line(lines, r"Zahlungsziel\s*:\s*(\d+)\s*Tage")
        inv = fields["invoice_date"].value
        if match and inv:
            from datetime import date
            due = date.fromisoformat(inv) + timedelta(days=int(match.group(1)))
            fields["due_date"] = FieldValue(due.isoformat(), 0.85, line, "inferred")

    def _payment_terms(self, lines, fields):
        for pattern in (r"Zahlungsbedingungen\s*:\s*(.+)$",
                        r"(Zahlungsziel\s*:.+)$",
                        r"(Zahlbar ohne Abzug.+)$"):
            line, match = _find_line(lines, pattern)
            if match:
                fields["payment_terms"] = FieldValue(
                    match.group(1).strip(), 0.90, line, "label-regex")
                return

    def _iban(self, lines, fields):
        for line in lines:
            match = IBAN_RE.search(line)
            if match:
                fields["iban"] = FieldValue(
                    normalise_iban(match.group(0)), 0.97, line.strip(), "label-regex")
                return

    def _totals(self, lines, fields):
        def money_field(name, patterns, conf=0.96):
            for pattern in patterns:
                line, _ = _find_line(lines, pattern)
                if line:
                    amount = last_money_amount(line)
                    if amount is not None:
                        fields[name] = FieldValue(amount, conf, line, "label-regex")
                        return line
            return None

        money_field("net_amount", [r"Nettobetrag\s*:", r"Summe netto\s*:"])
        money_field("gross_amount",
                    [r"Bruttobetrag\s*:", r"Gesamtbetrag\s*:", r"Rechnungsbetrag\s*:"])
        discount_line = money_field(
            "discount_amount", [r"Rabatt[^:]*:", r"abzgl\.\s*Rabatt[^:]*:"], conf=0.94)
        if discount_line and fields["discount_amount"].value is not None:
            fields["discount_amount"].value = abs(fields["discount_amount"].value)
        if fields["discount_amount"].value is None:
            fields["discount_amount"] = FieldValue(0.0, 0.70, "", "inferred")
        vat_line, vat_match = _find_line(
            lines, r"(?:MwSt\.?|Umsatzsteuer|Mehrwertsteuer)\s*\(?\s*(\d+(?:,\d+)?)\s*%")
        if vat_match:
            fields["vat_rate"] = FieldValue(
                parse_german_number(vat_match.group(1)), 0.97, vat_line, "label-regex")
            amount = last_money_amount(vat_line)
            if amount is not None:
                fields["vat_amount"] = FieldValue(amount, 0.96, vat_line, "label-regex")

    # -- line items -------------------------------------------------------
    _ITEM_PATTERNS = [
        # 10 x Druckerpapier à 24,90 € = 249,00 €
        re.compile(r"^\s*(\d+(?:,\d+)?)\s*x\s+(.+?)\s+à\s+([\d.,]+)\s*€?\s*=\s*([\d.,]+)"),
        # Beschreibung | 2 | 150,00 € | 300,00 €
        re.compile(r"^\s*(.+?)\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.,]+)\s*€?\s*\|\s*([\d.,]+)"),
        # 1. Beschreibung – 3 Stk. x 49,90 € … 149,70 €
        re.compile(r"^\s*\d+\.\s+(.+?)\s*[–-]\s*(\d+(?:,\d+)?)\s*Stk\.\s*x\s*([\d.,]+)\s*€?\s*[.…]+\s*([\d.,]+)"),
        # Table row without €: Beschreibung    4    120,00    480,00
        re.compile(r"^\s*(\S.*?)\s{2,}(\d+(?:,\d+)?)\s{2,}([\d.]+,\d{2})\s{2,}([\d.]+,\d{2})\s*$"),
    ]

    def _line_items(self, lines) -> list[LineItem]:
        items: list[LineItem] = []
        for raw in lines:
            line = raw.strip()
            if not line or "SYNTHETISCHE" in line.upper():
                continue
            for idx, pattern in enumerate(self._ITEM_PATTERNS):
                match = pattern.match(line)
                if not match:
                    continue
                if idx == 0:
                    qty_s, desc, unit_s, total_s = match.groups()
                else:
                    desc, qty_s, unit_s, total_s = match.groups()
                qty = parse_german_number(qty_s)
                unit = parse_german_number(unit_s)
                total = parse_german_number(total_s)
                if None in (qty, unit, total):
                    continue
                items.append(LineItem(desc.strip(" ."), qty, unit, total, line))
                break
        return items


class OllamaExtractor:
    """Optional local-LLM extractor (Ollama). Never required.

    Enabled only when BELEGPILOT_OLLAMA_MODEL is set. It asks a local model
    for JSON fields, then merges: deterministic values win unless missing
    or low-confidence. Any error (server down, bad JSON) returns the
    deterministic result unchanged — the system degrades, never breaks.
    """

    def __init__(self, base: Optional[Extractor] = None,
                 url: Optional[str] = None, model: Optional[str] = None,
                 opener=None):
        self.base = base or DeterministicExtractor()
        self.url = url or os.getenv("BELEGPILOT_OLLAMA_URL", "http://localhost:11434")
        self.model = model or os.getenv("BELEGPILOT_OLLAMA_MODEL", "")
        self._opener = opener or urllib.request.urlopen

    def extract(self, text: str) -> ExtractionResult:
        result = self.base.extract(text)
        if not self.model:
            return result
        try:
            llm_fields = self._call_llm(text)
        except Exception:
            return result  # deterministic fallback, by design
        for name, value in llm_fields.items():
            if name not in result.fields or value in (None, ""):
                continue
            current = result.fields[name]
            if current.value is None or current.confidence < 0.80:
                result.fields[name] = FieldValue(value, 0.75, "LLM extraction", "llm")
        return result

    def _call_llm(self, text: str) -> dict:
        prompt = (
            "Extract these fields from the German invoice as JSON only, "
            "null when absent: " + ", ".join(FIELD_NAMES) +
            ". Dates as YYYY-MM-DD, amounts as numbers.\n\n" + text[:6000]
        )
        payload = json.dumps({
            "model": self.model, "prompt": prompt,
            "stream": False, "format": "json",
        }).encode("utf-8")
        request = urllib.request.Request(
            f"{self.url}/api/generate", data=payload,
            headers={"Content-Type": "application/json"})
        with self._opener(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
        return json.loads(body["response"])


def default_extractor() -> Extractor:
    """Deterministic, wrapped by Ollama only when a model is configured."""
    if os.getenv("BELEGPILOT_OLLAMA_MODEL"):
        return OllamaExtractor()
    return DeterministicExtractor()
