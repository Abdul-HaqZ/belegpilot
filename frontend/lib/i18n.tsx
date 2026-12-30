"use client";

// English is the starting language. German is one click away, top right,
// and the choice is remembered. Sample invoices stay German in both
// modes — that is the document content, labelled as such.

import { useCallback, useEffect, useState } from "react";

export type Lang = "en" | "de";
const KEY = "belegpilot-lang";

export function useLang() {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    const saved = window.localStorage.getItem(KEY);
    if (saved === "de" || saved === "en") setLangState(saved);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    window.localStorage.setItem(KEY, next);
  }, []);
  return { lang, setLang, t: STRINGS[lang] };
}

export function LangSwitcher({ lang, setLang }: { lang: Lang; setLang: (l: Lang) => void }) {
  return (
    <div className="inline-flex overflow-hidden rounded-lg border border-slate-300 bg-white text-sm font-semibold" role="group" aria-label="Language / Sprache">
      {(["en", "de"] as Lang[]).map((l) => (
        <button
          key={l}
          type="button"
          aria-pressed={lang === l}
          onClick={() => setLang(l)}
          className={`px-3 py-1.5 uppercase ${lang === l ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}

const en = {
  liveDemo: "BelegPilot · live demo",
  headline: "German invoices, checked before they reach accounting.",
  intro: "BelegPilot reads a supplier invoice, pulls out the fields that matter, and checks the maths. Anything uncertain goes to a person, not straight into the books.",
  audience: "Built for small German businesses and the accountants who clean up after their paperwork.",
  steps: [
    ["1 · Read", "Paste or load an invoice. Fields and line items are extracted with a confidence score each."],
    ["2 · Check", "Totals, VAT and IBAN are validated. Errors are flagged, not hidden."],
    ["3 · Approve", "A reviewer corrects what is flagged and approves. Every change is logged."],
  ] as [string, string][],
  resultsLabel: "Measured results",
  resultsTitle: "How well it works",
  metric1: "field accuracy on noisy, OCR-style invoice text",
  metric2value: "4 of 4",
  metric2: "planted errors caught, with no false alarms on the clean set",
  metric3value: "21 tests",
  metric3: "backend tests covering extraction, validation and review",
  basis: "Measured on 16 synthetic German invoices written for this project. Clean text scores 100% — treat that as an upper bound, not a promise. No production accuracy is claimed yet.",
  openWorkspace: "Open the demo workspace",
  viewCode: "View the code",
  syntheticNote: "Synthetic sample data only. Demo state resets on cold starts — do not enter real invoices.",
  builtBy: "Built by Abdul Haq Zulfiqar.",
  sampleContentNote: "Sample invoices are German documents in both languages — that is the content being checked.",
  workspaceLabel: "Workspace",
  navNew: "New invoice",
  navQueue: "Review queue",
  navReview: "Review",
  navOverview: "Overview",
  counts: (total: number, review: number, approved: number) =>
    `${total} invoices · ${review} need review · ${approved} approved`,
  workspaceNote: "Live demo — synthetic sample data only. State resets on cold starts/redeploys; do not enter real invoices.",
  loadSample: "Load a synthetic sample (German document)",
  chooseSample: "Choose sample…",
  synthetic: "synthetic",
  pasteLabel: "…or paste invoice text (German)",
  extract: "Extract & validate",
  upload: "Upload .txt",
  pdfNote: "PDF intake is a designed seam, not wired yet — the API says so honestly (415).",
  queueTitle: (n: number) => `Review queue (${n})`,
  noNumber: "no number",
  noTotal: "no total",
  errors: (n: number) => `${n} error(s)`,
  selectInvoice: "Select or create an invoice to review it.",
  syntheticDemoData: "synthetic demo data",
  pseudonymise: "Pseudonymise PII",
  exportJson: "Export JSON",
  exportXml: "Export XML (draft)",
  exportXmlTitle: "Draft only — not certified XRechnung/ZUGFeRD",
  approve: "Approve",
  flagsTitle: (n: number) => `Validation flags (${n})`,
  extractedFields: "Extracted fields",
  save: "Save",
  source: "Source",
  lineItems: "Line items",
  colDescription: "Description",
  colQty: "Qty",
  colUnit: "Unit",
  colTotal: "Total",
  sourceDocument: "Source document (German)",
  auditLog: "Audit log",
  noEntries: "No entries yet.",
  footer: "Synthetic demo data. The XML export is a draft, not certified XRechnung/ZUGFeRD. Pseudonymisation is not anonymisation. Built by Abdul Haq Zulfiqar.",
  confidence: (pct: number) => `Confidence ${pct}%`,
  backendError: "Backend unreachable. Is FastAPI running on :8000?",
  genericError: "Something went wrong",
  status: { ready: "ready", needs_review: "needs review", approved: "approved" } as Record<string, string>,
  fields: {
    supplier_name: "Supplier", supplier_address: "Supplier address", customer_name: "Customer",
    invoice_number: "Invoice number", invoice_date: "Invoice date", due_date: "Due date",
    payment_terms: "Payment terms", iban: "IBAN", discount_amount: "Discount (€)",
    net_amount: "Net amount (€)", vat_rate: "VAT rate (%)", vat_amount: "VAT amount (€)",
    gross_amount: "Gross amount (€)",
  } as Record<string, string>,
  issue: (code: string, message: string) => message,
};

const de: typeof en = {
  liveDemo: "BelegPilot · Live-Demo",
  headline: "Deutsche Rechnungen, geprüft vor der Buchhaltung.",
  intro: "BelegPilot liest eine Lieferantenrechnung, zieht die wichtigen Felder heraus und prüft die Beträge. Was unsicher ist, geht an einen Menschen — nicht direkt in die Bücher.",
  audience: "Für kleine deutsche Betriebe und die Buchhalter, die ihren Papierkram aufräumen.",
  steps: [
    ["1 · Lesen", "Rechnung einfügen oder laden. Felder und Positionen werden mit Konfidenzwert extrahiert."],
    ["2 · Prüfen", "Summen, MwSt. und IBAN werden validiert. Fehler werden markiert, nicht versteckt."],
    ["3 · Freigeben", "Ein Prüfer korrigiert die Markierungen und gibt frei. Jede Änderung wird protokolliert."],
  ],
  resultsLabel: "Gemessene Ergebnisse",
  resultsTitle: "Wie gut es funktioniert",
  metric1: "Feldgenauigkeit bei verrauschtem, OCR-ähnlichem Rechnungstext",
  metric2value: "4 von 4",
  metric2: "eingebaute Fehler erkannt, keine Fehlalarme im sauberen Set",
  metric3value: "21 Tests",
  metric3: "Backend-Tests für Extraktion, Validierung und Prüfung",
  basis: "Gemessen an 16 synthetischen deutschen Rechnungen, die für dieses Projekt geschrieben wurden. Sauberer Text erreicht 100 % — das ist eine Obergrenze, kein Versprechen. Eine Produktionsgenauigkeit wird noch nicht behauptet.",
  openWorkspace: "Demo-Arbeitsbereich öffnen",
  viewCode: "Code ansehen",
  syntheticNote: "Nur synthetische Beispieldaten. Der Demo-Zustand wird bei Kaltstarts zurückgesetzt — keine echten Rechnungen eingeben.",
  builtBy: "Gebaut von Abdul Haq Zulfiqar.",
  sampleContentNote: "Beispielrechnungen sind in beiden Sprachen deutsche Dokumente — das ist der geprüfte Inhalt.",
  workspaceLabel: "Arbeitsbereich",
  navNew: "Neue Rechnung",
  navQueue: "Prüfwarteschlange",
  navReview: "Prüfung",
  navOverview: "Übersicht",
  counts: (total, review, approved) =>
    `${total} Rechnungen · ${review} zu prüfen · ${approved} freigegeben`,
  workspaceNote: "Live-Demo — nur synthetische Beispieldaten. Zustand wird bei Kaltstarts/Neubereitstellungen zurückgesetzt; keine echten Rechnungen eingeben.",
  loadSample: "Synthetisches Beispiel laden (deutsches Dokument)",
  chooseSample: "Beispiel wählen…",
  synthetic: "synthetisch",
  pasteLabel: "…oder Rechnungstext einfügen (deutsch)",
  extract: "Extrahieren & validieren",
  upload: ".txt hochladen",
  pdfNote: "PDF-Eingang ist eine geplante Schnittstelle, noch nicht angeschlossen — die API sagt das ehrlich (415).",
  queueTitle: (n) => `Prüfwarteschlange (${n})`,
  noNumber: "keine Nummer",
  noTotal: "keine Summe",
  errors: (n) => `${n} Fehler`,
  selectInvoice: "Rechnung auswählen oder erstellen, um sie zu prüfen.",
  syntheticDemoData: "synthetische Demo-Daten",
  pseudonymise: "Personendaten pseudonymisieren",
  exportJson: "JSON exportieren",
  exportXml: "XML exportieren (Entwurf)",
  exportXmlTitle: "Nur Entwurf — keine zertifizierte XRechnung/ZUGFeRD",
  approve: "Freigeben",
  flagsTitle: (n) => `Validierungshinweise (${n})`,
  extractedFields: "Extrahierte Felder",
  save: "Speichern",
  source: "Quelle",
  lineItems: "Positionen",
  colDescription: "Beschreibung",
  colQty: "Menge",
  colUnit: "Einzelpreis",
  colTotal: "Summe",
  sourceDocument: "Quelldokument (deutsch)",
  auditLog: "Prüfprotokoll",
  noEntries: "Noch keine Einträge.",
  footer: "Synthetische Demo-Daten. Der XML-Export ist ein Entwurf, keine zertifizierte XRechnung/ZUGFeRD. Pseudonymisierung ist keine Anonymisierung. Gebaut von Abdul Haq Zulfiqar.",
  confidence: (pct) => `Konfidenz ${pct} %`,
  backendError: "Backend nicht erreichbar. Läuft FastAPI auf :8000?",
  genericError: "Etwas ist schiefgelaufen",
  status: { ready: "bereit", needs_review: "Prüfung nötig", approved: "freigegeben" },
  fields: {
    supplier_name: "Lieferant", supplier_address: "Lieferantenadresse", customer_name: "Kunde",
    invoice_number: "Rechnungsnummer", invoice_date: "Rechnungsdatum", due_date: "Fälligkeitsdatum",
    payment_terms: "Zahlungsbedingungen", iban: "IBAN", discount_amount: "Rabatt (€)",
    net_amount: "Nettobetrag (€)", vat_rate: "MwSt.-Satz (%)", vat_amount: "MwSt.-Betrag (€)",
    gross_amount: "Bruttobetrag (€)",
  },
  // Backend messages arrive in English with figures; render the German
  // meaning per code and keep the figures from the original message.
  issue: (code, message) => {
    const nums = message.match(/-?\d+(?:\.\d+)?/g)?.join(", ");
    const map: Record<string, string> = {
      missing_field: "Pflichtfeld konnte nicht extrahiert werden.",
      low_confidence: "Feld mit niedriger Extraktionskonfidenz — bitte prüfen.",
      gross_mismatch: "Netto + MwSt. ergibt nicht den Bruttobetrag.",
      vat_mismatch: "MwSt. stimmt nicht mit Satz und Nettobetrag überein.",
      vat_rate_implausible: "MwSt.-Satz ist kein üblicher deutscher Satz (0/7/19).",
      line_sum_mismatch: "Positionssumme minus Rabatt ergibt nicht den Nettobetrag.",
      line_total_mismatch: "Menge × Einzelpreis ergibt nicht die Positionssumme.",
      iban_invalid: "IBAN besteht die Mod-97-Prüfsumme nicht oder ist keine 22-stellige deutsche IBAN. Nicht auf dieses Konto zahlen.",
      due_before_invoice: "Fälligkeitsdatum liegt vor dem Rechnungsdatum.",
      date_unparseable: "Ein Datumsfeld ist nicht im ISO-Format.",
      negative_amount: "Betrag ist negativ — Gutschrift?",
    };
    const text = map[code] ?? message;
    return nums && !["iban_invalid", "due_before_invoice", "date_unparseable", "missing_field"].includes(code)
      ? `${text} (${nums})`
      : text;
  },
};

export const STRINGS = { en, de };
