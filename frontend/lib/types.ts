// Mirrors backend/app/schemas.py — the API contract, typed on both sides.

export interface FieldValue {
  value: string | number | null;
  confidence: number;
  source: string;
  method: string;
}

export interface LineItem {
  description: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  source: string;
}

export interface ValidationIssue {
  code: string;
  severity: "error" | "warning";
  field: string;
  message: string;
}

export type InvoiceStatus = "ready" | "needs_review" | "approved";

export interface InvoiceSummary {
  id: number;
  source_name: string;
  synthetic: boolean;
  status: InvoiceStatus;
  supplier_name: string | null;
  invoice_number: string | null;
  gross_amount: number | null;
  issue_count: number;
  error_count: number;
}

export interface Invoice {
  id: number;
  source_name: string;
  raw_text: string;
  synthetic: boolean;
  status: InvoiceStatus;
  fields: Record<string, FieldValue>;
  line_items: LineItem[];
  issues: ValidationIssue[];
}

export interface AuditEntry {
  id: number;
  invoice_id: number;
  action: string;
  field: string;
  old_value: string;
  new_value: string;
  actor: string;
  created_at: string | null;
}

export interface Sample {
  name: string;
  text: string;
  synthetic: boolean;
}

export const FIELD_LABELS: Record<string, string> = {
  supplier_name: "Supplier",
  supplier_address: "Supplier address",
  customer_name: "Customer",
  invoice_number: "Invoice number",
  invoice_date: "Invoice date",
  due_date: "Due date",
  payment_terms: "Payment terms",
  iban: "IBAN",
  discount_amount: "Discount (€)",
  net_amount: "Net amount (€)",
  vat_rate: "VAT rate (%)",
  vat_amount: "VAT amount (€)",
  gross_amount: "Gross amount (€)",
};

export const NUMERIC_FIELDS = new Set([
  "discount_amount", "net_amount", "vat_rate", "vat_amount", "gross_amount",
]);
