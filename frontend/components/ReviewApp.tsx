"use client";

// Human review queue: the product centre of BelegPilot.
// Extracted fields sit next to the source text, each with confidence and
// validation flags, so a reviewer corrects in seconds and every
// correction lands in the audit log.

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  FIELD_LABELS, NUMERIC_FIELDS,
  type AuditEntry, type Invoice, type InvoiceSummary, type Sample,
} from "@/lib/types";

const STATUS_STYLES: Record<string, string> = {
  ready: "bg-emerald-100 text-emerald-800",
  needs_review: "bg-amber-100 text-amber-800",
  approved: "bg-sky-100 text-sky-800",
};

function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS_STYLES[status] ?? "bg-slate-200"}`}>
      {status.replace("_", " ")}
    </span>
  );
}

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const colour = value >= 0.9 ? "bg-emerald-500" : value >= 0.8 ? "bg-amber-500" : "bg-red-500";
  return (
    <div className="flex items-center gap-2" title={`Confidence ${pct}%`}>
      <div className="h-1.5 w-16 rounded bg-slate-200">
        <div className={`h-1.5 rounded ${colour}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs text-slate-500">{pct}%</span>
    </div>
  );
}

export default function ReviewApp() {
  const [invoices, setInvoices] = useState<InvoiceSummary[]>([]);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [selected, setSelected] = useState<Invoice | null>(null);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [draftText, setDraftText] = useState("");
  const [privacy, setPrivacy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [view, setView] = useState<"welcome" | "workspace">("welcome");

  useEffect(() => {
    const sync = () => {
      const hash = window.location.hash;
      if (hash === "" || hash === "#") setView("welcome");
      else setView("workspace");
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const refreshList = useCallback(async () => {
    setInvoices(await api.listInvoices());
  }, []);

  const openInvoice = useCallback(async (id: number, privacyMode = privacy) => {
    const [invoice, entries] = await Promise.all([
      api.getInvoice(id, privacyMode),
      api.audit(id),
    ]);
    setSelected(invoice);
    setAudit(entries);
    setEdits({});
  }, [privacy]);

  useEffect(() => {
    (async () => {
      try {
        const [list, sampleList] = await Promise.all([api.listInvoices(), api.listSamples()]);
        setInvoices(list);
        setSamples(sampleList);
        if (list.length > 0) {
          const first = list.find((i) => i.status === "needs_review") ?? list[0];
          await openInvoice(first.id, false);
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : "Backend unreachable. Is FastAPI running on :8000?");
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function guard(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  const submitText = () =>
    guard(async () => {
      const created = await api.createInvoice(draftText, "pasted-text");
      setDraftText("");
      await refreshList();
      await openInvoice(created.id);
    });

  const loadSample = (sample: Sample) =>
    guard(async () => {
      const created = await api.createInvoice(sample.text, sample.name, true);
      await refreshList();
      await openInvoice(created.id);
    });

  const upload = (file: File) =>
    guard(async () => {
      const created = await api.uploadInvoice(file);
      await refreshList();
      await openInvoice(created.id);
    });

  const saveField = (field: string) =>
    guard(async () => {
      if (!selected) return;
      const raw = edits[field] ?? "";
      const value = NUMERIC_FIELDS.has(field) ? Number(raw.replace(",", ".")) : raw;
      const updated = await api.correctField(selected.id, field, value);
      setSelected(updated);
      setAudit(await api.audit(selected.id));
      await refreshList();
    });

  const approve = () =>
    guard(async () => {
      if (!selected) return;
      setSelected(await api.approve(selected.id));
      setAudit(await api.audit(selected.id));
      await refreshList();
    });

  const togglePrivacy = (next: boolean) => {
    setPrivacy(next);
    if (selected) void guard(() => openInvoice(selected.id, next));
  };

  const issuesByField = new Map<string, string[]>();
  selected?.issues.forEach((issue) => {
    issuesByField.set(issue.field, [...(issuesByField.get(issue.field) ?? []), issue.message]);
  });

  const needsReview = invoices.filter((i) => i.status === "needs_review").length;
  const approved = invoices.filter((i) => i.status === "approved").length;

  if (view === "welcome") {
    return (
      <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col justify-center p-4 sm:p-8">
        <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">BelegPilot · live demo</p>
        <h1 className="mt-2 max-w-2xl text-4xl font-bold tracking-tight sm:text-5xl">
          German invoices, checked before they reach accounting.
        </h1>
        <p className="mt-4 max-w-2xl text-lg text-slate-600">
          BelegPilot reads a supplier invoice, pulls out the fields that
          matter, and checks the maths. Anything uncertain goes to a person,
          not straight into the books.
        </p>
        <p className="mt-3 max-w-2xl text-slate-600">
          Built for small German businesses and the accountants who clean up
          after their paperwork.
        </p>

        <ol className="mt-8 grid gap-3 sm:grid-cols-3">
          {[
            ["1 · Read", "Paste or load an invoice. Fields and line items are extracted with a confidence score each."],
            ["2 · Check", "Totals, VAT and IBAN are validated. Errors are flagged, not hidden."],
            ["3 · Approve", "A reviewer corrects what is flagged and approves. Every change is logged."],
          ].map(([title, body]) => (
            <li key={title} className="rounded-xl bg-white p-4 shadow-sm">
              <h2 className="font-semibold">{title}</h2>
              <p className="mt-1 text-sm text-slate-600">{body}</p>
            </li>
          ))}
        </ol>

        <section aria-label="Measured results" className="mt-6 rounded-xl bg-white p-4 shadow-sm sm:p-5">
          <h2 className="font-semibold">How well it works</h2>
          <div className="mt-3 grid gap-4 sm:grid-cols-3">
            <div><p className="text-2xl font-bold">92.7%</p><p className="text-sm text-slate-600">field accuracy on noisy, OCR-style invoice text</p></div>
            <div><p className="text-2xl font-bold">4 of 4</p><p className="text-sm text-slate-600">planted errors caught, with no false alarms on the clean set</p></div>
            <div><p className="text-2xl font-bold">21 tests</p><p className="text-sm text-slate-600">backend tests covering extraction, validation and review</p></div>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Measured on 16 synthetic German invoices written for this project.
            Clean text scores 100% — treat that as an upper bound, not a
            promise. No production accuracy is claimed yet.
          </p>
        </section>

        <div className="mt-8 flex flex-wrap items-center gap-3">
          <a href="#workspace" className="rounded-lg bg-slate-900 px-6 py-3 font-semibold text-white">
            Open the demo workspace
          </a>
          <a href="https://github.com/Abdul-HaqZ/belegpilot" className="rounded-lg border border-slate-300 bg-white px-6 py-3 font-semibold">
            View the code
          </a>
        </div>
        <p className="mt-4 max-w-2xl rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900" role="note">
          Synthetic sample data only. Demo state resets on cold starts — do
          not enter real invoices.
        </p>
        <footer className="mt-10 text-xs text-slate-500">Built by Abdul Haq Zulfiqar.</footer>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl p-4 sm:p-6">
      <header className="sticky top-0 z-10 -mx-4 mb-6 border-b border-slate-200 bg-slate-100/95 px-4 py-3 backdrop-blur sm:-mx-6 sm:px-6">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <a href="#" className="text-lg font-bold tracking-tight">BelegPilot</a>
          <nav aria-label="Workspace" className="flex flex-wrap gap-x-4 gap-y-1 text-sm font-medium text-slate-600">
            <a className="hover:text-slate-900" href="#intake">New invoice</a>
            <a className="hover:text-slate-900" href="#queue">Review queue</a>
            <a className="hover:text-slate-900" href="#review">Review</a>
            <a className="hover:text-slate-900" href="#">Overview</a>
          </nav>
          <p className="ml-auto text-sm text-slate-500">
            {invoices.length} invoices · {needsReview} need review · {approved} approved
          </p>
        </div>
      </header>
      <p className="mb-6 max-w-3xl rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900" role="note">
        Live demo — synthetic sample data only. State resets on cold
        starts/redeploys; do not enter real invoices.
      </p>

      {error && (
        <div role="alert" className="mb-4 rounded-lg border border-red-300 bg-red-50 p-3 text-red-800">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[340px_1fr] [&>*]:min-w-0">
        {/* Intake + queue */}
        <section className="space-y-6" id="intake">
          <div className="rounded-xl bg-white p-4 shadow-sm">
            <h2 className="mb-3 font-semibold">New invoice</h2>
            <label className="mb-1 block text-sm text-slate-600" htmlFor="sample">
              Load a synthetic sample
            </label>
            <select
              id="sample"
              className="mb-3 w-full rounded-lg border border-slate-300 p-2"
              defaultValue=""
              onChange={(e) => {
                const sample = samples.find((s) => s.name === e.target.value);
                if (sample) void loadSample(sample);
              }}
            >
              <option value="" disabled>Choose sample…</option>
              {samples.map((s) => (
                <option key={s.name} value={s.name}>{s.name} (synthetic)</option>
              ))}
            </select>
            <label className="mb-1 block text-sm text-slate-600" htmlFor="paste">
              …or paste invoice text
            </label>
            <textarea
              id="paste"
              className="mb-3 h-36 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              placeholder="Rechnungsnummer: …"
            />
            <div className="flex flex-wrap items-center gap-2">
              <button
                className="rounded-lg bg-slate-900 px-4 py-2 font-semibold text-white disabled:opacity-50"
                disabled={busy || draftText.trim().length < 10}
                onClick={() => void submitText()}
              >
                Extract &amp; validate
              </button>
              <label className="cursor-pointer rounded-lg border border-slate-300 px-4 py-2 font-semibold">
                Upload .txt
                <input
                  type="file"
                  accept=".txt,text/plain"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) void upload(file);
                  }}
                />
              </label>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              PDF intake is a designed seam, not wired yet — the API says so honestly (415).
            </p>
          </div>

          <div className="scroll-mt-24 rounded-xl bg-white p-4 shadow-sm" id="queue">
            <h2 className="mb-3 font-semibold">Review queue ({invoices.length})</h2>
            <ul className="space-y-2">
              {invoices.map((invoice) => (
                <li key={invoice.id}>
                  <button
                    className={`w-full rounded-lg border p-3 text-left hover:border-slate-400 ${
                      selected?.id === invoice.id ? "border-slate-900" : "border-slate-200"
                    }`}
                    onClick={() => void guard(() => openInvoice(invoice.id))}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-medium">
                        {invoice.supplier_name ?? invoice.source_name}
                      </span>
                      <StatusBadge status={invoice.status} />
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {invoice.invoice_number ?? "no number"} ·{" "}
                      {invoice.gross_amount != null
                        ? `${invoice.gross_amount.toFixed(2)} €`
                        : "no total"}
                      {invoice.synthetic ? " · synthetic" : ""}
                      {invoice.error_count > 0 ? ` · ${invoice.error_count} error(s)` : ""}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Detail / review */}
        <section className="scroll-mt-24 rounded-xl bg-white p-4 shadow-sm sm:p-6" id="review">
          {!selected ? (
            <p className="text-slate-500">Select or create an invoice to review it.</p>
          ) : (
            <>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-semibold">
                    {String(selected.fields.supplier_name?.value ?? selected.source_name)}
                  </h2>
                  <p className="text-sm text-slate-500">
                    {selected.source_name}
                    {selected.synthetic ? " · synthetic demo data" : ""}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={selected.status} />
                  <label className="flex items-center gap-1 text-sm">
                    <input
                      type="checkbox"
                      checked={privacy}
                      onChange={(e) => togglePrivacy(e.target.checked)}
                    />
                    Pseudonymise PII
                  </label>
                  <a className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold"
                     href={`/api/invoices/${selected.id}/export.json`}>
                    Export JSON
                  </a>
                  <a className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold"
                     href={`/api/invoices/${selected.id}/export.xml`}
                     title="Draft only — not certified XRechnung/ZUGFeRD">
                    Export XML (draft)
                  </a>
                  <button
                    className="rounded-lg bg-emerald-600 px-4 py-1.5 font-semibold text-white disabled:opacity-50"
                    disabled={busy || selected.status === "approved"}
                    onClick={() => void approve()}
                  >
                    Approve
                  </button>
                </div>
              </div>

              {selected.issues.length > 0 && (
                <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-3">
                  <h3 className="mb-1 font-semibold text-amber-900">
                    Validation flags ({selected.issues.length})
                  </h3>
                  <ul className="list-inside list-disc text-sm text-amber-900">
                    {selected.issues.map((issue, i) => (
                      <li key={i}><code>{issue.code}</code> — {issue.message}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid gap-6 xl:grid-cols-2 [&>*]:min-w-0">
                <div>
                  <h3 className="mb-2 font-semibold">Extracted fields</h3>
                  <div className="space-y-3">
                    {Object.entries(FIELD_LABELS).map(([field, label]) => {
                      const fv = selected.fields[field];
                      const flagged = issuesByField.has(field);
                      return (
                        <div key={field} className={`rounded-lg border p-3 ${flagged ? "border-amber-400" : "border-slate-200"}`}>
                          <div className="mb-1 flex items-center justify-between gap-2">
                            <label className="text-sm font-medium" htmlFor={`field-${field}`}>
                              {label}
                            </label>
                            {fv && <ConfidenceBar value={fv.confidence} />}
                          </div>
                          <div className="flex gap-2">
                            <input
                              id={`field-${field}`}
                              className="min-w-0 flex-1 rounded-lg border border-slate-300 p-2"
                              value={edits[field] ?? (fv?.value == null ? "" : String(fv.value))}
                              onChange={(e) => setEdits({ ...edits, [field]: e.target.value })}
                            />
                            <button
                              className="rounded-lg border border-slate-300 px-3 font-semibold disabled:opacity-50"
                              disabled={busy || edits[field] === undefined}
                              onClick={() => void saveField(field)}
                            >
                              Save
                            </button>
                          </div>
                          {fv?.source && (
                            <p className="mt-1 truncate text-xs text-slate-500" title={fv.source}>
                              Source ({fv.method}): {fv.source}
                            </p>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  <h3 className="mb-2 mt-6 font-semibold">Line items</h3>
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-slate-500">
                        <th className="py-1 pr-2">Description</th>
                        <th className="py-1 pr-2">Qty</th>
                        <th className="py-1 pr-2">Unit</th>
                        <th className="py-1">Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selected.line_items.map((item, i) => (
                        <tr key={i} className="border-b border-slate-100">
                          <td className="py-1 pr-2">{item.description}</td>
                          <td className="py-1 pr-2">{item.quantity}</td>
                          <td className="py-1 pr-2">{item.unit_price.toFixed(2)} €</td>
                          <td className="py-1">{item.line_total.toFixed(2)} €</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div>
                  <h3 className="mb-2 font-semibold">Source document</h3>
                  <pre className="max-h-[720px] overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-mono text-xs">
                    {selected.raw_text}
                  </pre>
                  <h3 className="mb-2 mt-6 font-semibold">Audit log</h3>
                  <ul className="space-y-1 text-sm text-slate-600">
                    {audit.map((entry) => (
                      <li key={entry.id}>
                        <code>{entry.action}</code>
                        {entry.field ? ` ${entry.field}: ${entry.old_value} → ${entry.new_value}` : ` ${entry.new_value}`}
                        {" "}· {entry.actor}
                      </li>
                    ))}
                    {audit.length === 0 && <li>No entries yet.</li>}
                  </ul>
                </div>
              </div>
            </>
          )}
        </section>
      </div>

      <footer className="mt-6 text-xs text-slate-500">
        Synthetic demo data. The XML export is a draft, not certified
        XRechnung/ZUGFeRD. Pseudonymisation is not anonymisation. Built by
        Abdul Haq Zulfiqar.
      </footer>
    </main>
  );
}
