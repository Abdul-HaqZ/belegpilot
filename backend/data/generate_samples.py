#!/usr/bin/env python3
"""Generate the synthetic German sample invoices + gold labels.

ALL data here is invented for demonstration/evaluation: fictional companies,
fictional customers, checksum-valid but fictional IBANs. No real invoice,
person, or bank account is represented. Regenerate with:

    python3 data/generate_samples.py

Four of the sixteen invoices contain one deliberately planted error each
(wrong gross total, wrong VAT amount, invalid IBAN checksum, line items
that do not sum to the net amount). The gold file records the values *as
printed* (so extraction accuracy is measured fairly) plus the validation
issue codes the system is expected to catch.
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.parsing import format_german_money as eur, group_iban, make_german_iban

HERE = Path(__file__).resolve().parent
SAMPLES_DIR = HERE / "samples"

# supplier, street, plz+city, customer, invoice_no, invoice_date,
# due (explicit date or ("days", n)), items[(desc, qty, unit_price)],
# vat_rate, discount_percent, layout, planted_error
SPECS = [
    ("Müller Bürobedarf GmbH", "Torstraße 140", "10119 Berlin",
     "Kanzlei Beispiel & Partner", "RE-2026-0101", date(2026, 1, 12),
     ("days", 14),
     [("Druckerpapier A4, 80 g (Karton)", 10, 24.90),
      ("Tonerpatrone schwarz, kompatibel", 4, 39.50),
      ("Ordner Rückenbreite 8 cm, blau", 25, 3.20)],
     19, 0, "A", None),
    ("Gebäudereinigung Klarsicht e.K.", "Am Sandberg 7", "50667 Köln",
     "Hausverwaltung Musterstadt GmbH", "2026/0042", date(2026, 1, 15),
     date(2026, 1, 29),
     [("Unterhaltsreinigung Bürofläche, Januar", 1, 850.00),
      ("Fensterreinigung innen und außen", 1, 240.00)],
     19, 0, "B", None),
    ("Buchhandlung Seitenblick GmbH", "Marktplatz 3", "72070 Tübingen",
     "Stadtbibliothek Beispielhausen", "RB-8841", date(2026, 2, 2),
     ("days", 30),
     [("Fachbuch: Einführung in die Buchhaltung", 12, 34.95),
      ("Kinderbuch: Der kleine Drache", 30, 12.99)],
     7, 0, "C", None),
    ("IT-Systemhaus Nordlicht GmbH", "Hafenstraße 22", "20457 Hamburg",
     "Logistik Beispiel GmbH", "INV-2026-117", date(2026, 2, 5),
     date(2026, 2, 19),
     [("Managed-Service-Pauschale Februar", 1, 499.00),
      ("Arbeitsplatz-Einrichtung (Stunde)", 6, 95.00),
      ("SSD 1 TB NVMe", 3, 89.90)],
     19, 5, "D", None),
    ("Bäckerei Krümel & Sohn", "Hauptstraße 58", "01067 Dresden",
     "Café Sonnenschein", "2026-009", date(2026, 2, 9),
     ("days", 7),
     [("Roggenmischbrot 1 kg", 40, 3.80),
      ("Croissant, Butter", 60, 1.60),
      ("Käsekuchen, ganz", 5, 18.50)],
     7, 0, "A", None),
    ("Elektro Voltmann GmbH", "Industrieweg 9", "44135 Dortmund",
     "Wohnungsbau Beispiel eG", "RE26-0311", date(2026, 2, 16),
     date(2026, 3, 2),
     [("LED-Panel 60x60, 36 W", 18, 42.75),
      ("Installationsmaterial pauschal", 1, 120.00),
      ("Monteurstunde", 8, 68.00)],
     19, 0, "B", "gross_mismatch"),
    ("Praxisbedarf Sanitas GmbH", "Klinikstraße 4", "80331 München",
     "Arztpraxis Dr. Beispiel", "S-2026-2210", date(2026, 2, 20),
     ("days", 14),
     [("Einmalhandschuhe Nitril, Gr. M (100 Stk.)", 20, 8.90),
      ("Desinfektionsmittel 5 l", 6, 27.40)],
     19, 0, "C", None),
    ("Spedition Fernweh GmbH", "Güterbahnhof 12", "90402 Nürnberg",
     "Handelshaus Beispiel KG", "FR-2026-077", date(2026, 3, 2),
     date(2026, 3, 16),
     [("Transport München–Nürnberg, 2 Paletten", 1, 385.00),
      ("Transport Nürnberg–Würzburg, 1 Palette", 1, 210.00),
      ("Standgeld je angefangene Stunde", 2, 45.00)],
     19, 0, "D", "vat_mismatch"),
    ("Gärtnerei Grünblick", "Feldweg 1", "79104 Freiburg",
     "Hotel Beispielhof", "GG-2026-15", date(2026, 3, 6),
     ("days", 10),
     [("Frühjahrsbepflanzung Terrasse", 1, 620.00),
      ("Kräuterpflanzen sortiert", 24, 4.50)],
     7, 0, "A", None),
    ("Softwareatelier Pixelwerk GmbH", "Kreuzbergstraße 30", "10965 Berlin",
     "Start-up Beispiel GmbH", "PW-2026-031", date(2026, 3, 10),
     date(2026, 3, 24),
     [("UX-Konzept und Wireframes (Tagessatz)", 3, 720.00),
      ("Prototyp-Umsetzung (Stunde)", 12, 110.00)],
     19, 10, "B", None),
    ("Autohaus Geschwindigkeit GmbH", "Rennweg 88", "70565 Stuttgart",
     "Fuhrpark Beispiel GmbH", "AH-99120", date(2026, 3, 13),
     ("days", 14),
     [("Inspektion Fahrzeugflotte, Fahrzeug 1", 1, 349.00),
      ("Bremsbeläge vorne, Satz", 2, 129.95),
      ("Motoröl 5W-30, Liter", 16, 14.50)],
     19, 0, "C", "iban_invalid"),
    ("Catering Feinschmecker GmbH", "Genussweg 5", "60311 Frankfurt am Main",
     "Firma Beispiel Events", "CF-2026-204", date(2026, 3, 18),
     date(2026, 4, 1),
     [("Buffet für 40 Personen", 40, 28.50),
      ("Getränkepauschale je Person", 40, 9.90),
      ("Servicepersonal (Stunde)", 10, 32.00)],
     19, 0, "D", None),
    ("Druckerei Farbenfroh e.K.", "Papiergasse 2", "04109 Leipzig",
     "Verein Beispielkultur e.V.", "DF-2026-66", date(2026, 3, 23),
     ("days", 21),
     [("Plakate A2, 4/0-farbig", 100, 2.85),
      ("Flyer A5, beidseitig", 1000, 0.19),
      ("Versandkosten", 1, 14.90)],
     19, 0, "A", "line_sum_mismatch"),
    ("Heizung & Sanitär Warmbad GmbH", "Rohrstraße 17", "30159 Hannover",
     "Familie Beispiel", "HS-2026-118", date(2026, 3, 27),
     date(2026, 4, 10),
     [("Wartung Gastherme inkl. Messung", 1, 189.00),
      ("Dichtungssatz", 1, 24.60),
      ("Anfahrt pauschal", 1, 39.00)],
     19, 0, "B", None),
    ("Landwirtschaft Hof Sonnenfeld", "Ackerweg 3", "99084 Erfurt",
     "Bioladen Beispiel", "HSF-2026-04", date(2026, 4, 1),
     ("days", 14),
     [("Kartoffeln, festkochend, 25-kg-Sack", 8, 21.00),
      ("Eier, Freilandhaltung, 10er-Pack", 60, 3.40),
      ("Honig, 500-g-Glas", 24, 7.90)],
     7, 0, "C", None),
    ("Beratung Klartext GmbH", "Strategieallee 1", "10115 Berlin",
     "Mittelstand Beispiel GmbH", "BK-2026-009", date(2026, 4, 7),
     date(2026, 4, 21),
     [("Prozessanalyse (Tagessatz)", 2, 950.00),
      ("Workshop-Moderation (Tagessatz)", 1, 950.00),
      ("Ergebnisbericht", 1, 450.00)],
     19, 0, "D", None),
]

EXPECTED_ISSUES = {
    "gross_mismatch": ["gross_mismatch"],
    "vat_mismatch": ["vat_mismatch"],
    "iban_invalid": ["iban_invalid"],
    "line_sum_mismatch": ["line_sum_mismatch"],
}


def totals(items, vat_rate, discount_pct):
    subtotal = round(sum(q * p for _, q, p in items), 2)
    discount = round(subtotal * discount_pct / 100, 2)
    net = round(subtotal - discount, 2)
    vat = round(net * vat_rate / 100, 2)
    gross = round(net + vat, 2)
    return subtotal, discount, net, vat, gross


def de_date(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def render(spec, index, iban, printed):
    (supplier, street, city, customer, inv_no, inv_date, due,
     items, vat_rate, discount_pct, layout, _err) = spec
    subtotal, discount, net, vat, gross = printed
    due_date = due if isinstance(due, date) else inv_date + timedelta(days=due[1])
    terms = (f"Zahlungsziel: {due[1]} Tage netto" if isinstance(due, tuple)
             else "Zahlbar ohne Abzug bis zum Fälligkeitsdatum")
    lines = []
    if layout == "A":
        lines += [supplier, street, city, "",
                  f"Rechnung an: {customer}", "",
                  f"Rechnungsnummer: {inv_no}",
                  f"Rechnungsdatum: {de_date(inv_date)}",
                  f"Fälligkeitsdatum: {de_date(due_date)}", "",
                  "Positionen:"]
        for desc, qty, price in items:
            lines.append(f"{qty:g} x {desc} à {eur(price)} = {eur(qty * price)}")
        lines += ["", f"Zwischensumme: {eur(subtotal)}"]
        if discount:
            lines.append(f"Rabatt {discount_pct:g}%: -{eur(discount)}")
        lines += [f"Nettobetrag: {eur(net)}",
                  f"MwSt. {vat_rate:g}%: {eur(vat)}",
                  f"Bruttobetrag: {eur(gross)}", "",
                  terms, f"IBAN: {group_iban(iban)}"]
    elif layout == "B":
        lines += [supplier, f"{street} · {city}", "",
                  "RECHNUNG", "",
                  f"Kunde: {customer}",
                  f"Rechnung Nr. {inv_no} vom {de_date(inv_date)}",
                  f"Zahlbar bis: {de_date(due_date)}", ""]
        for desc, qty, price in items:
            lines.append(f"{desc} | {qty:g} | {eur(price)} | {eur(qty * price)}")
        lines += ["", f"Nettobetrag: {eur(net)}"]
        if discount:
            lines.insert(len(lines) - 1, f"Rabatt {discount_pct:g}%: -{eur(discount)}")
            lines.insert(len(lines) - 2, f"Zwischensumme: {eur(subtotal)}")
        lines += [f"zzgl. Umsatzsteuer {vat_rate:g}%: {eur(vat)}",
                  f"Gesamtbetrag: {eur(gross)}", "",
                  f"Zahlungsbedingungen: {terms}",
                  f"Bankverbindung IBAN {group_iban(iban)}"]
    elif layout == "C":
        lines += [supplier, street, city, f"rechnung@{supplier.split()[0].lower()}-beispiel.de",
                  "", f"Rechnung an: {customer}", "",
                  f"Rechnungs-Nr.: {inv_no}",
                  f"Datum: {de_date(inv_date)}",
                  f"Fällig am: {de_date(due_date)}", ""]
        for i, (desc, qty, price) in enumerate(items, 1):
            lines.append(f"{i}. {desc} – {qty:g} Stk. x {eur(price)} … {eur(qty * price)}")
        lines += ["", f"Summe netto: {eur(net)}"]
        if discount:
            lines.insert(len(lines) - 1, f"abzgl. Rabatt {discount_pct:g}%: -{eur(discount)}")
            lines.insert(len(lines) - 2, f"Zwischensumme: {eur(subtotal)}")
        lines += [f"Mehrwertsteuer ({vat_rate:g}%): {eur(vat)}",
                  f"Rechnungsbetrag: {eur(gross)}", "",
                  terms, f"IBAN: {group_iban(iban)}"]
    else:  # layout D, table-like, no € on item rows
        lines += [supplier, street, city, "",
                  f"Kunde: {customer}", "",
                  f"Rechnungsnummer: {inv_no}",
                  f"Rechnungsdatum: {de_date(inv_date)}",
                  f"Fälligkeitsdatum: {de_date(due_date)}", "",
                  "Bezeichnung            Menge   Einzelpreis   Gesamt"]
        for desc, qty, price in items:
            lines.append(
                f"{desc[:36]:<38}  {qty:g}   "
                f"{eur(price).replace(' €', '')}   {eur(qty * price).replace(' €', '')}"
            )
        lines += ["", f"Zwischensumme: {eur(subtotal)}"]
        if discount:
            lines.append(f"Rabatt {discount_pct:g}%: -{eur(discount)}")
        lines += [f"Nettobetrag: {eur(net)}",
                  f"MwSt. {vat_rate:g}%: {eur(vat)}",
                  f"Bruttobetrag: {eur(gross)}", "",
                  terms, f"IBAN: {group_iban(iban)}"]
    header = "[SYNTHETISCHE DEMO-RECHNUNG – alle Angaben erfunden]\n"
    return header + "\n".join(lines) + "\n", due_date, terms


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    gold = []
    for i, spec in enumerate(SPECS, 1):
        (supplier, street, city, customer, inv_no, inv_date, due,
         items, vat_rate, discount_pct, layout, error) = spec
        subtotal, discount, net, vat, gross = totals(items, vat_rate, discount_pct)
        iban = make_german_iban("37040044", str(1000000 + i * 137))
        printed = [subtotal, discount, net, vat, gross]
        if error == "gross_mismatch":
            printed[4] = round(gross + 25.00, 2)
        elif error == "vat_mismatch":
            printed[3] = round(vat + 12.40, 2)
            printed[4] = round(net + printed[3], 2)
        elif error == "iban_invalid":
            iban = iban[:-1] + str((int(iban[-1]) + 1) % 10)
        elif error == "line_sum_mismatch":
            printed[2] = round(net - 30.00, 2)
            printed[3] = round(printed[2] * vat_rate / 100, 2)
            printed[4] = round(printed[2] + printed[3], 2)
        text, due_date, terms = render(spec, i, iban, printed)
        filename = f"sample-{i:02d}.txt"
        (SAMPLES_DIR / filename).write_text(text, encoding="utf-8")
        gold.append({
            "file": filename,
            "synthetic": True,
            "planted_error": error,
            "expected_issue_codes": EXPECTED_ISSUES.get(error, []),
            "fields": {
                "supplier_name": supplier,
                "supplier_address": f"{street}, {city}",
                "customer_name": customer,
                "invoice_number": inv_no,
                "invoice_date": inv_date.isoformat(),
                "due_date": due_date.isoformat(),
                "iban": iban,
                "discount_amount": printed[1],
                "net_amount": printed[2],
                "vat_rate": float(vat_rate),
                "vat_amount": printed[3],
                "gross_amount": printed[4],
                "line_item_count": len(items),
            },
        })
    (HERE / "gold.json").write_text(
        json.dumps(gold, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(gold)} synthetic samples and gold.json")


if __name__ == "__main__":
    main()
