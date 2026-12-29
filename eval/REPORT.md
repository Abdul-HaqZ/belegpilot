# BelegPilot evaluation report (measured, not claimed)

Dataset: 16 synthetic German invoices, 4 layouts, 19%/7% VAT, discounts, umlauts; 4 with one planted error each. All companies/IBANs fictional.

## Clean synthetic set

- Overall field exact-match accuracy: **100.0%** (16 documents x 12 fields)
- Document exact-match rate: **100.0%**
- Line-item count accuracy: **100.0%**
- Mean extraction latency: **0.49 ms/document** (deterministic parser, local machine)

| Field | Accuracy |
|---|---|
| supplier_name | 100.0% |
| supplier_address | 100.0% |
| customer_name | 100.0% |
| invoice_number | 100.0% |
| invoice_date | 100.0% |
| due_date | 100.0% |
| iban | 100.0% |
| discount_amount | 100.0% |
| net_amount | 100.0% |
| vat_rate | 100.0% |
| vat_amount | 100.0% |
| gross_amount | 100.0% |

## Noisy (OCR-style degraded) set

Same invoices after deterministic degradation: umlauts transliterated, € signs removed, label casing/spacing mangled, table columns collapsed.

- Overall field exact-match accuracy: **92.7%**
- Document exact-match rate: **37.5%**
- Line-item count accuracy: **100.0%**

Noisy-set failures (field: got vs want):

- `sample-01.txt` supplier_name: got `Mueller Buerobedarf GmbH` want `Müller Bürobedarf GmbH`
- `sample-01.txt` supplier_address: got `Torstrasse 140, 10119 Berlin` want `Torstraße 140, 10119 Berlin`
- `sample-02.txt` supplier_name: got `Gebaeudereinigung Klarsicht e.K.` want `Gebäudereinigung Klarsicht e.K.`
- `sample-02.txt` supplier_address: got `Am Sandberg 7, 50667 Koeln` want `Am Sandberg 7, 50667 Köln`
- `sample-03.txt` supplier_address: got `Marktplatz 3, 72070 Tuebingen` want `Marktplatz 3, 72070 Tübingen`
- `sample-04.txt` supplier_address: got `Hafenstrasse 22, 20457 Hamburg` want `Hafenstraße 22, 20457 Hamburg`
- `sample-05.txt` supplier_name: got `Baeckerei Kruemel & Sohn` want `Bäckerei Krümel & Sohn`
- `sample-05.txt` supplier_address: got `Hauptstrasse 58, 01067 Dresden` want `Hauptstraße 58, 01067 Dresden`
- `sample-07.txt` supplier_address: got `Klinikstrasse 4, 80331 Muenchen` want `Klinikstraße 4, 80331 München`
- `sample-08.txt` supplier_address: got `Gueterbahnhof 12, 90402 Nuernberg` want `Güterbahnhof 12, 90402 Nürnberg`
- `sample-09.txt` supplier_name: got `Gaertnerei Gruenblick` want `Gärtnerei Grünblick`
- `sample-10.txt` supplier_address: got `Kreuzbergstrasse 30, 10965 Berlin` want `Kreuzbergstraße 30, 10965 Berlin`
- `sample-14.txt` supplier_name: got `Heizung & Sanitaer Warmbad GmbH` want `Heizung & Sanitär Warmbad GmbH`
- `sample-14.txt` supplier_address: got `Rohrstrasse 17, 30159 Hannover` want `Rohrstraße 17, 30159 Hannover`

## Validation engine

- Planted errors caught: **4/4** (100.0%) — wrong gross, wrong VAT, invalid IBAN checksum, line-sum mismatch
- Clean documents with a false error: **0/12**

## Honest interpretation

The clean set's layouts informed the parser, so clean accuracy is an upper bound and a regression gate — not a real-world claim. The noisy set shows where the deterministic approach breaks (name transliteration, collapsed table spacing). The next evaluation step is a held-out set of real, consented, anonymised invoices the parser has never seen; until then, no production accuracy number is claimed anywhere.
