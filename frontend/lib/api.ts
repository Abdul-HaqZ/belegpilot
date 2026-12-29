import type { AuditEntry, Invoice, InvoiceSummary, Sample } from "./types";

// All calls go through the Next.js rewrite proxy (/api/* -> FastAPI).
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listInvoices: () => request<InvoiceSummary[]>("/api/invoices"),
  getInvoice: (id: number, privacy = false) =>
    request<Invoice>(`/api/invoices/${id}?privacy=${privacy}`),
  listSamples: () => request<Sample[]>("/api/samples"),
  createInvoice: (text: string, sourceName: string, synthetic = false) =>
    request<Invoice>("/api/invoices", {
      method: "POST",
      body: JSON.stringify({ text, source_name: sourceName, synthetic }),
    }),
  uploadInvoice: async (file: File): Promise<Invoice> => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch("/api/invoices/upload", {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail ?? `Upload failed (${response.status})`);
    }
    return response.json() as Promise<Invoice>;
  },
  correctField: (id: number, field: string, value: string | number) =>
    request<Invoice>(`/api/invoices/${id}/fields`, {
      method: "PATCH",
      body: JSON.stringify({ field, value }),
    }),
  approve: (id: number) =>
    request<Invoice>(`/api/invoices/${id}/approve`, { method: "POST" }),
  audit: (invoiceId: number) =>
    request<AuditEntry[]>(`/api/audit?invoice_id=${invoiceId}`),
};
