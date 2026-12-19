"use client";

import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { FinanceNavLinks } from "../components/FinanceNav";
import { toast } from "sonner";
import { ArrowLeft, Loader2, Banknote, Plus } from "lucide-react";
import api from "@/utils/api";
import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

function asList(data: any): any[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export default function FinanceClearancePage() {
  const { currentSchool } = useCurrentSchool();
  const schoolId = currentSchool?.id;
  const currency = currentSchool?.currency_symbol || currentSchool?.currency || "KES";
  const headers = schoolId ? { "X-School-ID": String(schoolId) } : undefined;
  const qc = useQueryClient();

  const [payOpen, setPayOpen] = useState(false);
  const [row, setRow] = useState<any>(null);
  const [amount, setAmount] = useState("");
  const [paymentDate, setPaymentDate] = useState(new Date().toISOString().slice(0, 10));
  const [method, setMethod] = useState("CASH");
  const [reference, setReference] = useState("");
  const [invoiceId, setInvoiceId] = useState("");
  const [saving, setSaving] = useState(false);
  const [extraName, setExtraName] = useState("");
  const [extraItemId, setExtraItemId] = useState<string>("");
  const [extraRouteId, setExtraRouteId] = useState<string>("");
  const [optionalCatalog, setOptionalCatalog] = useState<
    { code: string; fee_item_id: string; name: string; category: string }[]
  >([]);

  const [extraAmount, setExtraAmount] = useState("");
  const [addingExtra, setAddingExtra] = useState(false);
  const [invoiceLines, setInvoiceLines] = useState<
    Array<{
      id: string;
      description: string;
      category?: string;
      amount: number;
      original_amount?: number;
      discount_amount?: number;
      is_waived?: boolean;
    }>
  >([]);
  const [allocations, setAllocations] = useState<Record<string, string>>({});
  /** Local discount text while typing — applied on Enter / Apply, not each keystroke */
  const [discountDrafts, setDiscountDrafts] = useState<Record<string, string>>({});
  const [loadingLines, setLoadingLines] = useState(false);
  const [adjustingLine, setAdjustingLine] = useState<string | null>(null);
  const [structureCandidates, setStructureCandidates] = useState<any[]>([]);
  const [billingError, setBillingError] = useState<string | null>(null);
  const [pickingStructure, setPickingStructure] = useState(false);

  const listQ = useQuery({
    queryKey: ["awaiting-clearance", schoolId],
    enabled: !!schoolId,
    queryFn: async () => {
      const res = await api.get("/finance/awaiting-clearance/", { headers });
      const list = asList(res.data?.results ?? res.data);
      (list as any)._meta = res.data?.meta || null;
      return list;
    },
  });

  const structureLabel = (r: any) => {
    const named = String(r?.structure?.name || "").trim();
    // Backend already sends a single clean "Grade · Term N · Year"
    if (named && (named.includes("·") || /Term\s*[123]/i.test(named))) {
      return named;
    }
    const grade = r?.structure?.grade || r?.grade || "";
    let term = String(
      r?.structure?.period_name || r?.matched_term || r?.structure?.term || ""
    ).trim();
    let year = String(
      r?.structure?.academic_year || r?.matched_year || r?.structure?.year || ""
    ).trim();
    // Strip duplicated "Term" fragments inside term field
    const tm = term.match(/Term\s*([123])/i);
    if (tm) term = `Term ${tm[1]}`;
    const ym = year.match(/(20\d{2})/);
    if (ym) year = ym[1];
    // If term already embeds year, don't add year again
    if (term && year && term.includes(year)) year = "";
    const parts = [grade, term, year].filter((x) => x && String(x).trim());
    if (parts.length) return parts.join(" · ");
    return String(r?.structure?.raw_name || named || "").trim();
  };

  const mapLines = (lines: any[]) =>
    (lines || []).map((ln: any) => {
      // Prefer invoice line PK (line_id / id), never fee-item id
      const linePk = ln.line_id ?? ln.id;
      return {
        id: linePk != null && linePk !== "" ? String(linePk) : "",
        description: ln.description || ln.item_name || "Fee item",
        category: ln.category_name || ln.category || "",
        amount: Number(ln.amount || 0),
        original_amount: Number(ln.original_amount ?? ln.amount ?? 0),
        discount_amount: Number(ln.discount_amount || 0),
        is_waived: Boolean(ln.is_waived),
      };
    }).filter((ln) => ln.id && ln.id !== "undefined");

  const applyBilling = (billing: any, r: any) => {
    const invs = billing?.invoices || [];
    const iid = invs[0] ? String(invs[0].id) : "";
    setInvoiceId(iid);
    const mapped = mapLines(billing?.lines || []);
    setInvoiceLines(mapped);
    setDiscountDrafts(
      Object.fromEntries(
        mapped.map((ln) => [
          ln.id,
          ln.discount_amount && ln.discount_amount > 0
            ? String(ln.discount_amount)
            : "",
        ])
      )
    );
    const bal = Number(billing?.balance ?? r?.balance ?? 0);
    const due = Number(billing?.total_due ?? r?.total_due ?? 0);
    const payAmt = bal > 0 ? bal : due > 0 ? due : 0;
    setAmount(payAmt > 0 ? String(payAmt) : "");
    const err = billing?.error || null;
    setBillingError(err);
    setStructureCandidates(Array.isArray(billing?.candidates) ? billing.candidates : []);
    if (err) toast.message(String(err));
    // Manual allocation by default — waived lines locked at 0
    const nextAlloc: Record<string, string> = {};
    mapped.forEach((ln) => {
      nextAlloc[ln.id] = ln.is_waived ? "0" : "";
    });
    setAllocations(nextAlloc);
    setRow({
      ...r,
      ...billing,
      invoices: invs,
      lines: billing?.lines || [],
      total_due: due,
      balance: bal,
      structure: billing?.structure || r?.structure,
      matched_term: billing?.matched_term || billing?.structure?.period_name,
      matched_year: billing?.matched_year || billing?.structure?.academic_year,
    });
  };

  const loadInvoiceLines = async (id: string) => {
    if (!id) {
      setInvoiceLines([]);
      setAllocations({});
      return;
    }
    setLoadingLines(true);
    try {
      const res = await api.get(`/finance/invoices/${id}/`, { headers });
      setInvoiceLines(mapLines(Array.isArray(res.data?.lines) ? res.data.lines : []));
      setAllocations({});
    } catch {
      setInvoiceLines([]);
    } finally {
      setLoadingLines(false);
    }
  };

  const openPay = async (r: any, structureId?: string) => {
    setRow(r);
    setPaymentDate(new Date().toISOString().slice(0, 10));
    setMethod("CASH");
    setReference("");
    setExtraName("");
    setExtraAmount("");
    setInvoiceId("");
    setInvoiceLines([]);
    setAllocations({});
    setBillingError(null);
    setStructureCandidates([]);
    setPayOpen(true);
    setLoadingLines(true);
    try {
      const res = await api.get(`/finance/awaiting-clearance/${r.id}/prepare/`, {
        headers,
        params: structureId
          ? {
              structure_id: structureId,
              academic_year: r.matched_year,
              term: r.matched_term,
            }
          : undefined,
      });
      applyBilling(res.data, r);
    } catch (e: any) {
      toast.error(
        e?.response?.data?.detail || "Could not prepare billing for this student"
      );
      setAmount(r.balance > 0 ? String(r.balance) : "");
    } finally {
      setLoadingLines(false);
    }
  };

  const assignStructure = async (structureId: string) => {
    if (!row?.id) return;
    setPickingStructure(true);
    try {
      await openPay(row, structureId);
      toast.success("Fee structure applied");
    } finally {
      setPickingStructure(false);
    }
  };

  const adjustLine = async (
    lineId: string,
    payload: { waived?: boolean; discount?: number; reason?: string }
  ) => {
    setAdjustingLine(lineId);
    try {
      const res = await api.patch(
        `/finance/clearance/lines/${lineId}/`,
        payload,
        { headers }
      );
      if (res.data?.billing) {
        applyBilling(res.data.billing, row || {});
      } else if (res.data?.line) {
        const waived = Boolean(res.data.line.is_waived);
        setInvoiceLines((prev) =>
          prev.map((ln) =>
            ln.id === lineId
              ? {
                  ...ln,
                  amount: Number(res.data.line.amount),
                  original_amount: Number(res.data.line.original_amount),
                  discount_amount: Number(res.data.line.discount_amount),
                  is_waived: waived,
                }
              : ln
          )
        );
        if (waived) {
          setAllocations((prev) => ({ ...prev, [lineId]: "0" }));
        }
        if (res.data?.invoice) {
          const bal = Number(res.data.invoice.balance || 0);
          setAmount(bal > 0 ? String(bal) : "0");
        }
      }
      if (payload.waived && res.data?.line && !res.data.line.is_waived) {
        toast.error("Server did not save the waive — try again or use management command");
      } else {
        toast.success(
          payload.waived && res.data?.line?.is_waived
            ? "Line waived — balance updated (not counted as collection)"
            : "Line updated"
        );
      }
      qc.invalidateQueries({ queryKey: ["awaiting-clearance"] });
    } catch (e: any) {
      const st = e?.response?.status;
      const det = e?.response?.data?.detail || e?.response?.data || e?.message;
      console.error("clearance adjust failed", st, det);
      toast.error(
        typeof det === "string"
          ? det
          : st
            ? `Adjustment failed (${st})`
            : "Adjustment failed — is the backend migrated?"
      );
    } finally {
      setAdjustingLine(null);
    }
  };

  const allocTotal = Object.values(allocations).reduce(
    (s, v) => s + (Number(v) || 0),
    0
  );

  const applyProportional = () => {
    const active = invoiceLines.filter((l) => !l.is_waived);
    if (active.length === 0) {
      toast.message("All lines are waived — nothing to allocate");
      return;
    }
    const bal =
      Number(row?.balance) ||
      active.reduce((s, l) => s + (Number(l.amount) || 0), 0);
    const amt = Number(amount) > 0 ? Number(amount) : bal;
    if (amt <= 0) {
      toast.error("Enter amount received first");
      return;
    }
    if (!(Number(amount) > 0)) setAmount(String(amt));

    const weights = active.map((l) =>
      Math.max(0, Number(l.amount) || Number(l.original_amount) || 0)
    );
    const billTotal = weights.reduce((s, w) => s + w, 0);
    const next: Record<string, string> = {};
    // Waived always 0
    invoiceLines.forEach((ln) => {
      if (ln.is_waived) next[ln.id] = "0";
    });

    if (billTotal <= 0) {
      // Equal split across unwaived only; remainder on last unwaived
      let remaining = amt;
      active.forEach((ln, i) => {
        if (i === active.length - 1) {
          next[ln.id] = String(Math.round(remaining * 100) / 100);
        } else {
          const share = Math.round((amt / active.length) * 100) / 100;
          next[ln.id] = String(share);
          remaining -= share;
        }
      });
      setAllocations(next);
      return;
    }

    let remaining = amt;
    active.forEach((ln, i) => {
      const w = weights[i];
      if (i === active.length - 1) {
        next[ln.id] = String(Math.round(remaining * 100) / 100);
      } else {
        const share = Math.round((w / billTotal) * amt * 100) / 100;
        next[ln.id] = String(share);
        remaining -= share;
      }
    });
    setAllocations(next);
  };

  const applyToFirst = () => {
    const active = invoiceLines.filter((l) => !l.is_waived);
    if (active.length === 0) {
      toast.message("All lines are waived — nothing to allocate");
      return;
    }
    const bal =
      Number(row?.balance) ||
      active.reduce((s, l) => s + (Number(l.amount) || 0), 0);
    const amt = Number(amount) > 0 ? Number(amount) : bal;
    if (amt <= 0) {
      toast.error("Enter amount received first");
      return;
    }
    if (!(Number(amount) > 0)) setAmount(String(amt));
    const firstId = active[0].id;
    const next: Record<string, string> = {};
    invoiceLines.forEach((ln) => {
      if (ln.is_waived) next[ln.id] = "0";
      else if (ln.id === firstId) next[ln.id] = String(amt);
      else next[ln.id] = "0";
    });
    setAllocations(next);
  };


  // Allocation is manual by default; use Split / First-item buttons when needed

  
  useEffect(() => {
    if (!row?.id) return;
    let cancelled = false;
    (async () => {
      try {
        const { data } = await api.get("/finance/clearance-optional-items/", { headers });
        const list = Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : [];
        if (!cancelled) setOptionalCatalog(list);
      } catch {
        if (!cancelled) setOptionalCatalog([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [row?.id, headers]);

  const addExtra = async () => {

    if (!row?.id) return;
    const isOther = extraItemId === "other";
    const cat0 = optionalCatalog.find((c) => String(c.fee_item_id) === String(extraItemId));
    const isTransport0 = `${cat0?.name || ""} ${cat0?.category || ""}`.toLowerCase().includes("transport")
      || `${cat0?.name || ""}`.toLowerCase().includes("bus");
    if (isTransport0 && !extraRouteId) {
      toast.error("Select a transport route");
      return;
    }
    if ((!extraItemId || (isOther && !extraName.trim())) || !extraAmount || Number(extraAmount) <= 0) {
      toast.error(isOther || !extraItemId ? "Select a fee item (or Other + name) and amount" : "Enter amount");
      return;
    }
    setAddingExtra(true);
    try {
      const selected = optionalCatalog.find((c) => c.fee_item_id === extraItemId);
      const description = isOther
        ? extraName.trim()
        : selected?.name || extraName.trim() || "Fee";
      const res = await api.post(
        `/finance/awaiting-clearance/${row.id}/add-item/`,
        {
          description,
          amount: extraAmount,
          fee_item_id: isOther ? undefined : extraItemId || undefined,
          route_id: extraRouteId || undefined,
        },
        { headers }
      );
      const billing = res.data?.billing;
      if (billing) {
        // Refresh visible fee lines + balance (was only updating row meta before)
        applyBilling(billing, row || {});
      } else if (res.data?.line_id) {
        const prep = await api.get(`/finance/awaiting-clearance/${row.id}/prepare/`, {
          headers,
        });
        applyBilling(prep.data, row || {});
      }
      const label = extraName.trim();
      const n = Number(extraAmount);
      setExtraName("");
      setExtraItemId("");
      setExtraAmount("");
      toast.success(
        `Added ${label}${n ? ` · ${n.toLocaleString()}` : ""} — included in balance`
      );
      void qc.invalidateQueries({ queryKey: ["awaiting-clearance"] });
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Could not add item");
    } finally {
      setAddingExtra(false);
    }
  };

  const submit = async () => {
    if (!paymentDate) {
      toast.error("Payment date is required");
      return;
    }
    if (!amount || Number(amount) <= 0) {
      toast.error("Enter amount received");
      return;
    }
    if (!invoiceId) {
      toast.error("No invoice — create a fee structure for this grade, then reopen");
      return;
    }
    setSaving(true);
    try {
      const amt = Number(amount);
      const line_allocations = invoiceLines
        .map((ln) => ({
          line_id: ln.id,
          description: ln.description,
          category: ln.category || "",
          amount: Number(allocations[ln.id] || 0),
        }))
        .filter((r) => r.amount > 0);
      if (line_allocations.length > 0) {
        const sum = line_allocations.reduce((s, r) => s + r.amount, 0);
        if (Math.abs(sum - amt) > 0.05) {
          toast.error(
            `Allocation total (${sum.toLocaleString()}) must equal payment (${amt.toLocaleString()}).`
          );
          setSaving(false);
          return;
        }
      }
      const res = await api.post(
        "/finance/payments/",
        {
          invoice: invoiceId,
          amount: amt,
          payment_method: method,
          payment_date: paymentDate,
          reference_number: reference,
          notes: `Finance clearance — ${row?.admission_number || ""}`,
          ...(line_allocations.length ? { line_allocations } : {}),
        },
        { headers, timeout: 20000 }
      );
      // Close immediately — do not wait for list refetch
      setPayOpen(false);
      setSaving(false);
      toast.success(
        `Payment recorded${res.data?.receipt_number ? ` · ${res.data.receipt_number}` : ""}`
      );
      // Background refresh (non-blocking)
      void qc.invalidateQueries({ queryKey: ["awaiting-clearance"] });
      void qc.invalidateQueries({ queryKey: ["owner-standing"] });
      void qc.invalidateQueries({ queryKey: ["finance-dashboard"] });
    } catch (e: any) {
      const d = e?.response?.data;
      toast.error(
        d?.payment_date?.[0] || d?.detail || (typeof d === "object" ? JSON.stringify(d) : "Payment failed")
      );
      setSaving(false);
    }
  };

  const rows = listQ.data || [];
  const totalDue = useMemo(
    () => rows.reduce((s: number, r: any) => s + Number(r.balance || 0), 0),
    [rows]
  );

  const lines = row?.lines || [];
  const invoices = row?.invoices || [];

  return (
    <div className="space-y-6 p-4 sm:p-6 max-w-6xl mx-auto">
      <FinanceNavLinks />
      <div className="flex flex-wrap items-center gap-3">
        <Button asChild variant="outline" size="sm">
          <Link href="/dashboard/modules/finance">
            <ArrowLeft className="h-4 w-4 mr-1" /> Finance
          </Link>
        </Button>
        <div className="flex-1 min-w-[220px]">
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Banknote className="h-6 w-6 text-emerald-700" />
            Awaiting finance clearance
          </h1>
          <p className="text-sm text-muted-foreground">
            Fees load from the structure for the learner&apos;s grade, year and term. Add extra items
            (uniform, assessment book, etc.) before receiving payment.
          </p>
        </div>
      </div>

      <Card className="border-amber-100 bg-amber-50/50">
        <CardContent className="p-4 flex flex-wrap justify-between items-center gap-3">
          <span className="text-sm font-medium">Learners waiting</span>
          <span className="text-lg font-bold">{rows.length}</span>
          <span className="text-sm text-muted-foreground ml-auto">Open balances</span>
          <span className="text-lg font-bold">
            {currency} {totalDue.toLocaleString()}
          </span>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="border-b bg-slate-50/80">
          <CardTitle className="text-base">Clearance queue</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {listQ.isLoading ? (
            <p className="p-6 text-sm text-muted-foreground">Loading clearance queue…</p>
          ) : rows.length === 0 ? (
            <div className="p-8 text-center text-sm text-muted-foreground space-y-2">
              <p>No one awaiting clearance for this school.</p>
              <p className="text-xs">
                Confirm the school switcher is the school where you registered learners.
                Students must have status <strong>PENDING_CLEARANCE</strong>.
                On Students, set status filter to &quot;Pending finance clearance&quot; or &quot;All&quot;.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs uppercase text-slate-500 border-b">
                    <th className="py-3 px-4">Admission #</th>
                    <th className="py-3 px-4">Name</th>
                    <th className="py-3 px-4">Grade</th>
                    <th className="py-3 px-4">Structure</th>
                    <th className="py-3 px-4 text-right">Expected</th>
                    <th className="py-3 px-4 text-right">Balance</th>
                    <th className="py-3 px-4"></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r: any) => (
                    <tr key={r.id} className="border-b border-slate-100 hover:bg-slate-50/80">
                      <td className="py-3 px-4 font-mono text-xs">{r.admission_number}</td>
                      <td className="py-3 px-4 font-medium">{r.full_name}</td>
                      <td className="py-3 px-4">{r.grade || "—"}</td>
                      <td className="py-3 px-4 text-xs text-muted-foreground max-w-[220px]">
                        {structureLabel(r) || (
                          r.total_due > 0 || r.balance > 0 ? (
                            <span className="text-slate-500">Billed</span>
                          ) : (
                            <span className="text-rose-600">No structure for grade</span>
                          )
                        )}
                      </td>
                      <td className="py-3 px-4 text-right tabular-nums">
                        {Number(r.total_due || 0).toLocaleString()}
                      </td>
                      <td className="py-3 px-4 text-right font-semibold tabular-nums">
                        {Number(r.balance || 0).toLocaleString()}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Button size="sm" className="bg-emerald-600 text-white" onClick={() => openPay(r)}>
                          Receive payment
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Dialog open={payOpen} onOpenChange={setPayOpen}>
        <DialogContent className="w-[calc(100%-1.25rem)] sm:max-w-lg max-h-[90vh] overflow-y-auto">
        {(billingError || (!row?.structure && structureCandidates.length > 0)) && (
          <div className="mx-4 mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm space-y-2">
            <p className="font-medium text-amber-900">
              {billingError || "Select the fee structure for this learner"}
            </p>
            <p className="text-xs text-amber-800">
              Grade: {row?.grade || "—"} · Term/year from enrollment will be used when available.
            </p>
            <div className="max-h-40 overflow-y-auto space-y-1">
              {structureCandidates.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  disabled={pickingStructure}
                  onClick={() => void assignStructure(String(s.id))}
                  className="w-full text-left rounded-md border bg-white px-3 py-2 text-xs hover:border-primary hover:bg-primary/5"
                >
                  <span className="font-semibold">{s.name}</span>
                  <span className="text-muted-foreground">
                    {" · "}
                    {s.grade || "?"} · {s.period_name} · {s.academic_year}
                    {s.is_active === false ? " (inactive)" : ""}
                  </span>
                </button>
              ))}
            </div>
            {!structureCandidates.length && (
              <p className="text-xs text-amber-900">
                No structures found. Create one under Finance → Fee structures for this grade.
              </p>
            )}
          </div>
        )}

          <DialogHeader>
            <DialogTitle>
              Clearance — {row?.admission_number} {row?.full_name}
            </DialogTitle>
          </DialogHeader>

          <div className="rounded-lg border bg-slate-50 p-3 text-sm space-y-1">
            <p>
              <span className="text-muted-foreground">Grade:</span> {row?.grade || "—"}
            </p>
            <p>
              <span className="text-muted-foreground">Structure:</span>{" "}
              {structureLabel(row) || "Not found — create fee structure for this grade"}
            </p>
            <p>
              <span className="text-muted-foreground">Period:</span>{" "}
              {row?.matched_term || "—"} / {row?.matched_year || "—"}
            </p>
          </div>

          <div>
            <p className="text-sm font-medium mb-2">Expected fee lines</p>
            {lines.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No lines yet. Ensure a fee structure exists for this grade/year/term.
              </p>
            ) : (
              <ul className="text-sm border rounded-lg divide-y max-h-40 overflow-y-auto">
                {lines.map((ln: any) => (
                  <li key={ln.line_id} className="flex justify-between px-3 py-1.5">
                    <span>{ln.description}</span>
                    <span className="font-medium tabular-nums">
                      {Number(ln.amount || 0).toLocaleString()}
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <p className="text-sm font-semibold mt-2 flex justify-between">
              <span>Balance due (excludes waived)</span>
              <span>
                {currency} {Number(row?.balance ?? 0).toLocaleString()}
              </span>
            </p>
          </div>

          <div className="rounded-lg border border-dashed border-emerald-300 p-3 space-y-2">
            <p className="text-sm font-medium flex items-center gap-1">
              <Plus className="h-4 w-4" /> Add extra fee item
            </p>
            <p className="text-xs text-muted-foreground">
              Choose a standard optional fee (meals, books, assessment books, uniform,
              transport, misc). Use Other only when the charge is not in the list.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <div className="col-span-2 sm:col-span-1 space-y-2">
                <Label>Fee item</Label>
                <select
                  className="w-full h-10 rounded-md border border-input bg-background px-3 text-sm"
                  value={extraItemId}
                  onChange={(e) => {
                    const val = e.target.value;
                    setExtraItemId(val);
                    if (val !== "other") setExtraName("");
                    if (val === "other" || !val) return;
                    const amounts = (row as any)?.structure_line_amounts || {};
                    const prices = (row as any)?.structure_optional_prices || [];
                    const opt = (row as any)?.meals_optional;
                    const cat = optionalCatalog.find(
                      (c) => String(c.fee_item_id) === String(val)
                    );
                    const catName = String(cat?.name || "").trim().toLowerCase();
                    const name = `${catName} ${cat?.category || ""}`.toLowerCase();
                    const isMeals =
                      name.includes("lunch") ||
                      name.includes("meal") ||
                      name.includes("cater") ||
                      (opt?.item_id && String(val) === String(opt.item_id)) ||
                      (Array.isArray(opt?.item_ids) && opt.item_ids.map(String).includes(String(val)));
                    // Prefill from structure (by id, by name, or meals package)
                    let amt: number | null = null;
                    const byId = amounts[String(val)];
                    if (byId != null && Number(byId) > 0) amt = Number(byId);
                    if (amt == null && catName && amounts[`name:${catName}`] != null) {
                      amt = Number(amounts[`name:${catName}`]);
                    }
                    if (amt == null) {
                      const hit = prices.find(
                        (p: any) => String(p.fee_item_id) === String(val)
                      );
                      if (hit && Number(hit.amount) > 0) amt = Number(hit.amount);
                    }
                    if (amt == null && isMeals && opt?.amount != null && Number(opt.amount) > 0) {
                      amt = Number(opt.amount);
                    }
                    const isTransport =
                      name.includes("transport") ||
                      name.includes("bus") ||
                      (catName.includes("transport"));
                    const tOpt = (row as any)?.transport_optional;
                    if (isTransport && tOpt) {
                      const defRoute = tOpt.default_route_id || tOpt.assigned?.route_id || tOpt.routes?.[0]?.id;
                      if (defRoute) setExtraRouteId(String(defRoute));
                      const routeAmt =
                        tOpt.assigned?.amount ??
                        tOpt.routes?.find((r: any) => String(r.id) === String(defRoute))?.term_amount ??
                        tOpt.default_amount;
                      if (routeAmt != null && Number(routeAmt) > 0) {
                        amt = Number(routeAmt);
                      }
                    } else {
                      setExtraRouteId("");
                    }
                    if (amt != null && amt > 0) {
                      setExtraAmount(String(amt));
                    }
                  }}
                >
                  <option value="">Select optional fee…</option>
                  {optionalCatalog.map((c) => (
                    <option key={c.fee_item_id} value={c.fee_item_id}>
                      {c.category} — {c.name}
                    </option>
                  ))}
                  <option value="other">Other (custom name)…</option>
                </select>
                {extraItemId === "other" && (
                  <Input
                    value={extraName}
                    onChange={(e) => setExtraName(e.target.value)}
                    placeholder="Describe custom charge"
                  />
                )}
                {(() => {
                  const cat = optionalCatalog.find((c) => String(c.fee_item_id) === String(extraItemId));
                  const n = `${cat?.name || ""} ${cat?.category || ""}`.toLowerCase();
                  const isTransport = n.includes("transport") || n.includes("bus");
                  const tOpt = (row as any)?.transport_optional;
                  const routes = tOpt?.routes || [];
                  if (!isTransport || !routes.length) return null;
                  return (
                    <div className="space-y-1 mt-2">
                      <Label className="text-xs">Transport route</Label>
                      <select
                        className="w-full h-10 rounded-md border border-input bg-background px-3 text-sm"
                        value={extraRouteId}
                        onChange={(e) => {
                          const rid = e.target.value;
                          setExtraRouteId(rid);
                          const r = routes.find((x: any) => String(x.id) === String(rid));
                          if (r && Number(r.term_amount) > 0) {
                            setExtraAmount(String(r.term_amount));
                          }
                        }}
                      >
                        <option value="">Select route…</option>
                        {routes.map((r: any) => (
                          <option key={r.id} value={r.id}>
                            {r.name}
                            {r.distance_km != null ? ` · ${r.distance_km} km` : ""}
                            {` · KSh ${Number(r.term_amount || 0).toLocaleString()}`}
                          </option>
                        ))}
                      </select>
                      <p className="text-[11px] text-muted-foreground">
                        Charge follows the selected route (by distance). Adjust amount only for a discount.
                      </p>
                    </div>
                  );
                })()}
              </div>
              <div>
                <Label>Amount</Label>
                <Input
                  type="number"
                  value={extraAmount}
                  onChange={(e) => setExtraAmount(e.target.value)}
                />
              </div>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={addingExtra}
              onClick={addExtra}
            >
              {addingExtra ? <Loader2 className="h-4 w-4 animate-spin" /> : "Add to bill"}
            </Button>
          </div>


          {invoiceId && (
            <div className="rounded-lg border bg-slate-50 p-3 space-y-2">
              <div className="flex flex-wrap justify-between gap-2 items-center">
                <p className="text-sm font-medium">Allocate to fee items</p>
                <div className="flex gap-1">
                  <Button type="button" size="sm" variant="outline" onClick={applyProportional}>
                    Split across unwaived
                  </Button>
                  <Button type="button" size="sm" variant="outline" onClick={applyToFirst}>
                    All on first unwaived
                  </Button>
                </div>
              </div>
              {loadingLines ? (
                <p className="text-xs text-muted-foreground">Preparing fee lines…</p>
              ) : invoiceLines.length === 0 ? (
                <p className="text-xs text-muted-foreground">No line items.</p>
              ) : (
                <ul className="space-y-3">
                  {invoiceLines.map((ln) => (
                    <li key={ln.id} className="rounded-lg border bg-white p-2 space-y-1.5">
                      <div className="flex justify-between gap-2 text-sm">
                        <span className="font-medium truncate">{ln.description}</span>
                        <span className="tabular-nums shrink-0 text-right">
                          {ln.is_waived ? (
                            <span className="text-emerald-700">Waived</span>
                          ) : (
                            Number(ln.amount).toLocaleString()
                          )}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-2 items-center">
                        <label className="flex items-center gap-1.5 text-xs cursor-pointer">
                          <input
                            type="checkbox"
                            checked={!!ln.is_waived}
                            disabled={adjustingLine === ln.id}
                            onChange={(e) => {
                              const waived = e.target.checked;
                              // Optimistic UI — zero allocation on waived lines immediately
                              setInvoiceLines((prev) =>
                                prev.map((x) =>
                                  x.id === ln.id
                                    ? {
                                        ...x,
                                        is_waived: waived,
                                        amount: waived
                                          ? 0
                                          : Number(x.original_amount ?? x.amount ?? 0),
                                        discount_amount: waived ? 0 : x.discount_amount,
                                      }
                                    : x
                                )
                              );
                              setAllocations((prev) => ({
                                ...prev,
                                [ln.id]: waived ? "0" : prev[ln.id] || "",
                              }));
                              void adjustLine(ln.id, {
                                waived,
                                reason: waived ? "Waived at clearance" : "",
                              });
                            }}
                          />
                          Waive
                        </label>
                        <div className="flex items-center gap-1.5 text-xs flex-wrap">
                          <span className="text-muted-foreground shrink-0">Discount</span>
                          <Input
                            className="h-8 w-28"
                            type="text"
                            inputMode="decimal"
                            placeholder="e.g. 500"
                            disabled={!!ln.is_waived || adjustingLine === ln.id}
                            value={
                              discountDrafts[ln.id] !== undefined
                                ? discountDrafts[ln.id]
                                : ln.discount_amount
                                  ? String(ln.discount_amount)
                                  : ""
                            }
                            onChange={(e) => {
                              // Allow full amount entry — do not hit API per keystroke
                              const raw = e.target.value.replace(/[^0-9.]/g, "");
                              setDiscountDrafts((prev) => ({ ...prev, [ln.id]: raw }));
                            }}
                            onKeyDown={(e) => {
                              if (e.key !== "Enter") return;
                              e.preventDefault();
                              const raw = discountDrafts[ln.id] ?? e.currentTarget.value;
                              const d = Number(raw || 0);
                              if (Number.isNaN(d) || d < 0) {
                                toast.error("Enter a valid discount amount");
                                return;
                              }
                              const orig = Number(ln.original_amount ?? ln.amount ?? 0);
                              if (d > orig) {
                                toast.error(`Discount cannot exceed ${orig.toLocaleString()}`);
                                return;
                              }
                              void adjustLine(ln.id, {
                                waived: false,
                                discount: d,
                                reason: d > 0 ? "Discount at clearance" : "",
                              });
                            }}
                          />
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            className="h-8 px-2 text-xs"
                            disabled={!!ln.is_waived || adjustingLine === ln.id}
                            onClick={() => {
                              const raw = discountDrafts[ln.id] ?? "";
                              const d = Number(raw || 0);
                              if (raw === "") {
                                toast.message("Type the discount amount, then Apply");
                                return;
                              }
                              if (Number.isNaN(d) || d < 0) {
                                toast.error("Enter a valid discount amount");
                                return;
                              }
                              const orig = Number(ln.original_amount ?? ln.amount ?? 0);
                              if (d > orig) {
                                toast.error(`Discount cannot exceed ${orig.toLocaleString()}`);
                                return;
                              }
                              void adjustLine(ln.id, {
                                waived: false,
                                discount: d,
                                reason: d > 0 ? "Discount at clearance" : "",
                              });
                            }}
                          >
                            {adjustingLine === ln.id ? "…" : "Apply"}
                          </Button>
                          {!!ln.discount_amount && ln.discount_amount > 0 && !ln.is_waived && (
                            <span className="text-[11px] text-amber-700">
                              −{Number(ln.discount_amount).toLocaleString()} applied
                            </span>
                          )}
                        </div>
                        <Input
                          className="h-7 w-24 ml-auto"
                          type="number"
                          placeholder="Pay"
                          value={ln.is_waived ? "0" : allocations[ln.id] ?? ""}
                        disabled={!!ln.is_waived}
                          onChange={(e) =>
                            setAllocations((prev) => ({
                              ...prev,
                              [ln.id]: e.target.value,
                            }))
                          }
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              <p className="text-xs text-muted-foreground">
                Allocated {allocTotal.toLocaleString()}
                {amount ? ` / ${Number(amount).toLocaleString()}` : ""}
              </p>
            </div>
          )}

          <div className="space-y-3 border-t pt-3">
            <div>
              <Label>Payment date *</Label>
              <Input
                type="date"
                value={paymentDate}
                onChange={(e) => setPaymentDate(e.target.value)}
              />
            </div>
            <div>
              <Label>Invoice / term bill *</Label>
              <Select
                value={invoiceId || "none"}
                onValueChange={(v) => { const id = v === "none" ? "" : v; setInvoiceId(id); void loadInvoiceLines(id); }}
              >
                <SelectTrigger>
                  <SelectValue placeholder="Select invoice" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">Select…</SelectItem>
                  {invoices.map((inv: any) => (
                    <SelectItem key={inv.id} value={String(inv.id)}>
                      {inv.invoice_number} · {inv.term || "Term"} · bal{" "}
                      {Number(inv.balance ?? 0).toLocaleString()}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label>Amount received *</Label>
              <Input type="number" value={amount} onChange={(e) => setAmount(e.target.value)} />
            </div>
            <div>
              <Label>Method</Label>
              <Select value={method} onValueChange={setMethod}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="CASH">Cash</SelectItem>
                  <SelectItem value="M-PESA">M-Pesa</SelectItem>
                  <SelectItem value="BANK">Bank</SelectItem>
                  <SelectItem value="CHEQUE">Cheque</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label>Reference</Label>
              <Input value={reference} onChange={(e) => setReference(e.target.value)} />
            </div>
          </div>

          <DialogFooter className="gap-2 sm:gap-2">
            <Button
              type="button"
              variant="outline"
              className="min-w-[8.5rem] h-10"
              disabled={saving}
              onClick={() => setPayOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              disabled={saving}
              className="min-w-[8.5rem] h-10 bg-emerald-600 text-white hover:bg-emerald-700"
              onClick={submit}
            >
              {saving ? (
                <span className="inline-flex items-center gap-2">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Saving…
                </span>
              ) : (
                "Record payment"
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
