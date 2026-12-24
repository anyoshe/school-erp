"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import api from "@/utils/api";
import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";
import { toast } from "sonner";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Plus, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

interface FeeCategory {
  id: string | number;
  name: string;
  display_order?: number;
}

interface FeeItemRow {
  id: string;
  name: string;
  category_id: string;
  category_name: string;
  is_optional_default: boolean;
  selected: boolean;
  amount: string;
  is_optional: boolean;
}

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess?: () => void;
  structureId?: string | null;
  cloneFromId?: string | null;
}

const ADMISSION_PIPELINE_NAMES = new Set([
  "interview fee",
  "admission / registration fee",
  "admission fee",
  "registration fee",
]);

function isAdmissionPipelineFee(name: string, category?: string) {
  const n = (name || "").trim().toLowerCase();
  const c = (category || "").trim().toLowerCase();
  if (c === "admission & registration") return true;
  return ADMISSION_PIPELINE_NAMES.has(n);
}

function asList(data: unknown): any[] {
  if (Array.isArray(data)) return data;
  if (data && typeof data === "object") {
    const d = data as any;
    if (Array.isArray(d.results)) return d.results;
    if (Array.isArray(d.data)) return d.data;
  }
  return [];
}

function suggestStructureName(
  gradeName: string,
  periodType: string,
  periodName: string,
  year: string
) {
  const parts = [gradeName, periodName || periodType, year].filter(Boolean);
  return parts.join(" · ");
}

export default function FeeStructureForm({
  open,
  onOpenChange,
  onSuccess,
  structureId,
  cloneFromId,
}: Props) {
  const { currentSchool } = useCurrentSchool();
  const currencySymbol = currentSchool?.currency_symbol || "KES";

  const [formData, setFormData] = useState({
    name: "",
    description: "",
    grade_level: "",
    academic_year: new Date().getFullYear().toString(),
    billing_period_type: "term",
    period_name: "Term 1",
    is_active: true,
  });

  const [categories, setCategories] = useState<FeeCategory[]>([]);
  const [items, setItems] = useState<FeeItemRow[]>([]);
  const [gradeLevels, setGradeLevels] = useState<any[]>([]);
  const [nameTouched, setNameTouched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [customOpen, setCustomOpen] = useState<Record<string, boolean>>({});
  const [customDraft, setCustomDraft] = useState<
    Record<string, { name: string; amount: string; is_optional: boolean }>
  >({});

  const gradeName = useMemo(() => {
    const g = gradeLevels.find((x) => String(x.id) === String(formData.grade_level));
    return g?.name || "";
  }, [gradeLevels, formData.grade_level]);

  useEffect(() => {
    if (nameTouched || structureId) return;
    const suggested = suggestStructureName(
      gradeName,
      formData.billing_period_type,
      formData.period_name,
      formData.academic_year
    );
    if (suggested) {
      setFormData((prev) => ({ ...prev, name: suggested }));
    }
  }, [
    gradeName,
    formData.billing_period_type,
    formData.period_name,
    formData.academic_year,
    nameTouched,
    structureId,
  ]);

  const loadCatalog = useCallback(async () => {
    if (!currentSchool?.id) return;
    setLoading(true);
    try {
      const [catRes, itemRes, gradeRes] = await Promise.all([
        api.get("/finance/categories/", { timeout: 20000 }),
        api.get("/finance/items/", {
          params: { is_active: true, lite: 1 },
          timeout: 20000,
        }),
        api.get("/academics/grade-levels/", {
          params: { lite: 1 },
          timeout: 20000,
        }),
      ]);

      let cats = asList(catRes.data) as FeeCategory[];
      let feeItems = asList(itemRes.data);
      const grades = asList(gradeRes.data);

      if (cats.length < 7 || feeItems.length < 8) {
        await api.post(
          "/finance/items/ensure-catalog/",
          { force: true },
          { timeout: 45000 }
        );
        const [seededCategories, seededItems] = await Promise.all([
          api.get("/finance/categories/", { timeout: 20000 }),
          api.get("/finance/items/", {
            params: { is_active: true, lite: 1 },
            timeout: 20000,
          }),
        ]);
        cats = asList(seededCategories.data) as FeeCategory[];
        feeItems = asList(seededItems.data);
      }

      setGradeLevels(grades);

      const rows: FeeItemRow[] = feeItems
        .map((fi: any) => {
          const category_name =
            fi.category?.name ||
            cats.find((c) => String(c.id) === String(fi.category?.id ?? fi.category))
              ?.name ||
            "";
          return {
            id: String(fi.id),
            name: fi.name,
            category_id: String(fi.category?.id ?? fi.category_id ?? fi.category),
            category_name,
            is_optional_default: !!fi.is_optional,
            selected: false,
            amount: "",
            is_optional: !!fi.is_optional,
          };
        })
        .filter(
          (row: FeeItemRow) =>
            !isAdmissionPipelineFee(row.name, row.category_name)
        );
      setItems(rows);
      const itemCatIds = new Set(rows.map((r: FeeItemRow) => r.category_id));
      setCategories(
        cats
          .filter((c: any) => !isAdmissionPipelineFee("", c.name || ""))
          .filter((c: any) => itemCatIds.has(String(c.id)))
          .sort(
            (a: any, b: any) =>
              (a.display_order ?? 999) - (b.display_order ?? 999) ||
              String(a.name).localeCompare(String(b.name))
          )
      );
    } catch (e) {
      console.error(e);
      toast.error("Could not load fee catalogue");
    } finally {
      setLoading(false);
    }
  }, [currentSchool?.id]);

  const loadStructure = useCallback(async () => {
    const id = structureId || cloneFromId;
    if (!id) return;
    try {
      const { data } = await api.get(`/finance/structures/${id}/`);
      setFormData({
        name: cloneFromId ? `${data.name || ""} (copy)` : data.name || "",
        description: data.description || "",
        grade_level: String(data.grade_level?.id ?? data.grade_level ?? ""),
        academic_year: data.academic_year || new Date().getFullYear().toString(),
        billing_period_type: data.billing_period_type || "term",
        period_name: data.period_name || "Term 1",
        is_active: data.is_active !== false,
      });
      if (structureId) setNameTouched(true);

      const lines = data.structure_items || data.items || [];
      setItems((prev) => {
        const byId = new Map(prev.map((r) => [String(r.id), { ...r }]));
        for (const line of lines) {
          const rawItem = line.item?.id ?? line.item_id ?? line.item;
          const itemId = String(rawItem ?? "");
          if (!itemId || itemId === "undefined" || itemId === "null") continue;
          const amount = line.amount != null ? String(line.amount) : "";
          const optional = !!line.is_optional;
          const existing = byId.get(itemId);
          if (existing) {
            existing.selected = true;
            existing.amount = amount;
            existing.is_optional = optional;
          } else {
            // Line item not in catalogue list — still show so edit can save
            byId.set(itemId, {
              id: itemId,
              name: line.item_name || line.item?.name || "Fee item",
              category_id: String(
                line.category_id ?? line.item?.category_id ?? line.item?.category ?? ""
              ),
              category_name: line.category_name || line.item?.category?.name || "Fees",
              is_optional_default: optional,
              selected: true,
              amount,
              is_optional: optional,
            });
          }
        }
        return Array.from(byId.values());
      });
    } catch (e) {
      console.error(e);
      toast.error("Could not load structure");
    }
  }, [structureId, cloneFromId]);

  useEffect(() => {
    if (!open) return;
    setNameTouched(false);
    setCustomOpen({});
    setCustomDraft({});
    if (!structureId && !cloneFromId) {
      setFormData({
        name: "",
        description: "",
        grade_level: "",
        academic_year: new Date().getFullYear().toString(),
        billing_period_type: "term",
        period_name: "Term 1",
        is_active: true,
      });
    }
    (async () => {
      await loadCatalog();
      await loadStructure();
    })();
  }, [open, structureId, cloneFromId, loadCatalog, loadStructure]);

  const itemsByCategory = useMemo(() => {
    const map = new Map<string, FeeItemRow[]>();
    for (const cat of categories) {
      map.set(String(cat.id), []);
    }
    for (const item of items) {
      const list = map.get(item.category_id) || [];
      list.push(item);
      map.set(item.category_id, list);
    }
    return map;
  }, [categories, items]);

  const totalAmount = useMemo(() => {
    return items
      .filter((i) => i.selected)
      .reduce((s, i) => s + (Number(i.amount) || 0), 0);
  }, [items]);

  const toggleItem = (id: string, selected: boolean) => {
    setItems((prev) =>
      prev.map((r) => (r.id === id ? { ...r, selected } : r))
    );
  };

  const setAmount = (id: string, amount: string) => {
    setItems((prev) =>
      prev.map((r) => (r.id === id ? { ...r, amount, selected: true } : r))
    );
  };

  const setOptional = (id: string, is_optional: boolean) => {
    setItems((prev) =>
      prev.map((r) => (r.id === id ? { ...r, is_optional } : r))
    );
  };

  const handleAddCustom = async (categoryId: string) => {
    const draft = customDraft[categoryId] || {
      name: "",
      amount: "",
      is_optional: false,
    };
    const name = draft.name.trim();
    if (!name) {
      toast.error("Enter an item name");
      return;
    }
    const existing = items.find(
      (i) =>
        i.category_id === String(categoryId) &&
        i.name.toLowerCase() === name.toLowerCase()
    );
    if (existing) {
      setItems((prev) =>
        prev.map((r) =>
          r.id === existing.id
            ? {
                ...r,
                selected: true,
                amount: draft.amount || r.amount,
                is_optional: draft.is_optional,
              }
            : r
        )
      );
      toast.message("Using existing catalogue item");
      setCustomDraft((p) => ({
        ...p,
        [categoryId]: { name: "", amount: "", is_optional: false },
      }));
      return;
    }
    try {
      const { data } = await api.post("/finance/items/", {
        name,
        category: categoryId,
        is_optional: draft.is_optional,
        is_active: true,
        frequency: "per_term",
      });
      const newRow: FeeItemRow = {
        id: String(data.id),
        name: data.name || name,
        category_id: String(categoryId),
        category_name:
          categories.find((c) => String(c.id) === String(categoryId))?.name || "",
        is_optional_default: !!draft.is_optional,
        selected: true,
        amount: draft.amount || "",
        is_optional: !!draft.is_optional,
      };
      setItems((prev) => [...prev, newRow]);
      setCustomDraft((p) => ({
        ...p,
        [categoryId]: { name: "", amount: "", is_optional: false },
      }));
      toast.success("Custom item added to catalogue");
    } catch (e: any) {
      toast.error(
        e?.response?.data?.detail ||
          e?.response?.data?.name?.[0] ||
          "Could not create item"
      );
    }
  };

  const handleSave = async () => {
    if (!formData.grade_level) {
      toast.error("Select a grade");
      return;
    }
    if (!formData.name.trim()) {
      toast.error("Structure name is required");
      return;
    }
    const lines = items.filter((i) => i.selected && Number(i.amount) > 0);
    if (lines.length === 0) {
      toast.error("Select at least one item and enter an amount");
      return;
    }

    const payload: any = {
      name: formData.name.trim(),
      description: formData.description,
      grade_level: formData.grade_level,
      academic_year: formData.academic_year,
      billing_period_type: formData.billing_period_type,
      period_name: formData.period_name,
      is_active: formData.is_active,
      structure_items: lines.map((i) => ({
        item: Number.isFinite(Number(i.id)) ? Number(i.id) : i.id,
        amount: String(i.amount).replace(/,/g, ""),
        is_optional: !!i.is_optional,
      })),
    };
    // school is taken from X-School-ID on the server; include only on create
    if (!structureId && currentSchool?.id) {
      payload.school = currentSchool.id;
    }

    setSaving(true);
    try {
      if (structureId) {
        await api.patch(`/finance/structures/${structureId}/`, payload);
        toast.success("Fee structure updated");
      } else {
        await api.post("/finance/structures/", payload);
        toast.success("Fee structure created");
      }
      onOpenChange(false);
      onSuccess?.();
    } catch (e: any) {
      const d = e?.response?.data;
      let msg = "Could not save fee structure";
      if (d && typeof d === "object") {
        const parts: string[] = [];
        for (const [k, v] of Object.entries(d)) {
          if (typeof v === "string") parts.push(v);
          else if (Array.isArray(v)) parts.push(`${k}: ${v.join(", ")}`);
        }
        if (parts.length) msg = parts.slice(0, 4).join(" · ");
      }
      toast.error(String(msg));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            {structureId ? "Edit fee structure" : "Create fee structure"}
          </DialogTitle>
        </DialogHeader>

        <div className="space-y-6 py-2">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1 sm:col-span-2">
              <Label>Structure name</Label>
              <Input
                value={formData.name}
                onChange={(e) => {
                  setNameTouched(true);
                  setFormData({ ...formData, name: e.target.value });
                }}
                placeholder="e.g. Grade 4 · Term 1 · 2026"
              />
              <p className="text-xs text-muted-foreground">
                Prefills from grade, period and year — edit for your school&apos;s wording.
              </p>
            </div>
            <div className="space-y-1">
              <Label>Grade</Label>
              <Select
                value={formData.grade_level}
                onValueChange={(v) => setFormData({ ...formData, grade_level: v })}
              >
                <SelectTrigger>
                  <SelectValue placeholder="Select grade" />
                </SelectTrigger>
                <SelectContent>
                  {gradeLevels.map((g) => (
                    <SelectItem key={g.id} value={String(g.id)}>
                      {g.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Academic year</Label>
              <Input
                value={formData.academic_year}
                onChange={(e) =>
                  setFormData({ ...formData, academic_year: e.target.value })
                }
                placeholder="2026"
              />
            </div>
            <div className="space-y-1">
              <Label>Period type</Label>
              <Select
                value={formData.billing_period_type}
                onValueChange={(v) =>
                  setFormData({ ...formData, billing_period_type: v })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="term">Term</SelectItem>
                  <SelectItem value="semester">Semester</SelectItem>
                  <SelectItem value="monthly">Monthly</SelectItem>
                  <SelectItem value="full_year">Full year</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Period name</Label>
              <Input
                value={formData.period_name}
                onChange={(e) =>
                  setFormData({ ...formData, period_name: e.target.value })
                }
                placeholder="Term 1"
              />
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-semibold text-sm">Fee items by category</h3>
              <div className="text-sm font-bold text-teal-800">
                Total {currencySymbol} {totalAmount.toLocaleString()}
              </div>
            </div>
            <p className="text-xs text-muted-foreground">
              Select catalogue items and enter amounts. Names match finance kitties.
              Add a custom item only if it is not listed.
            </p>

            {loading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground py-8 justify-center">
                <Loader2 className="h-4 w-4 animate-spin" /> Loading catalogue…
              </div>
            ) : categories.length === 0 ? (
              <p className="text-sm text-amber-800 bg-amber-50 border border-amber-100 rounded-lg p-3">
                No categories yet. Open Finance once to seed the catalogue, then try again.
              </p>
            ) : (
              categories.map((cat) => {
                const catId = String(cat.id);
                const rows = itemsByCategory.get(catId) || [];
                const draft = customDraft[catId] || {
                  name: "",
                  amount: "",
                  is_optional: false,
                };
                return (
                  <div
                    key={catId}
                    className="border rounded-lg overflow-hidden bg-white"
                  >
                    <div className="bg-slate-50 px-3 py-2 font-medium text-sm border-b">
                      {cat.name}
                      <span className="ml-2 text-xs text-muted-foreground font-normal">
                        {rows.length} item{rows.length === 1 ? "" : "s"}
                      </span>
                    </div>
                    <div className="divide-y">
                      {rows.map((row) => (
                        <div
                          key={row.id}
                          className={cn(
                            "flex flex-wrap items-center gap-3 px-3 py-2",
                            row.selected && "bg-teal-50/40"
                          )}
                        >
                          <Checkbox
                            checked={row.selected}
                            onCheckedChange={(v) => toggleItem(row.id, !!v)}
                            id={`fi-${row.id}`}
                          />
                          <Label
                            htmlFor={`fi-${row.id}`}
                            className="flex-1 min-w-[8rem] text-sm font-normal cursor-pointer"
                          >
                            {row.name}
                          </Label>
                          <div className="flex items-center gap-1">
                            <span className="text-xs text-muted-foreground">
                              {currencySymbol}
                            </span>
                            <Input
                              className="w-28 h-8"
                              type="number"
                              min={0}
                              step="0.01"
                              placeholder="0"
                              value={row.amount}
                              onChange={(e) => setAmount(row.id, e.target.value)}
                            />
                          </div>
                          <div className="flex items-center gap-1.5">
                            <Checkbox
                              id={`opt-${row.id}`}
                              checked={row.is_optional}
                              onCheckedChange={(v) => setOptional(row.id, !!v)}
                            />
                            <Label
                              htmlFor={`opt-${row.id}`}
                              className="text-xs text-muted-foreground"
                            >
                              Optional
                            </Label>
                          </div>
                        </div>
                      ))}
                      {rows.length === 0 && (
                        <p className="text-xs text-muted-foreground px-3 py-2">
                          No catalogue items in this category yet.
                        </p>
                      )}
                    </div>

                    <div className="px-3 py-2 border-t bg-slate-50/50">
                      {!customOpen[catId] ? (
                        <button
                          type="button"
                          className="text-xs font-medium text-teal-800 hover:underline inline-flex items-center gap-1"
                          onClick={() =>
                            setCustomOpen((p) => ({ ...p, [catId]: true }))
                          }
                        >
                          <Plus className="h-3 w-3" /> Add custom item under {cat.name}
                        </button>
                      ) : (
                        <div className="space-y-2">
                          <p className="text-xs text-muted-foreground">
                            Creates a catalogue item for this school (reuse later).
                          </p>
                          <div className="flex flex-wrap gap-2 items-end">
                            <div className="space-y-1 flex-1 min-w-[10rem]">
                              <Label className="text-xs">Name</Label>
                              <Input
                                className="h-8"
                                value={draft.name}
                                onChange={(e) =>
                                  setCustomDraft((p) => ({
                                    ...p,
                                    [catId]: { ...draft, name: e.target.value },
                                  }))
                                }
                                placeholder="Item name"
                              />
                            </div>
                            <div className="space-y-1 w-28">
                              <Label className="text-xs">Amount</Label>
                              <Input
                                className="h-8"
                                type="number"
                                value={draft.amount}
                                onChange={(e) =>
                                  setCustomDraft((p) => ({
                                    ...p,
                                    [catId]: { ...draft, amount: e.target.value },
                                  }))
                                }
                              />
                            </div>
                            <Button
                              type="button"
                              size="sm"
                              variant="secondary"
                              onClick={() => handleAddCustom(catId)}
                            >
                              Add
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() =>
                                setCustomOpen((p) => ({ ...p, [catId]: false }))
                              }
                            >
                              Cancel
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            onClick={handleSave}
            disabled={saving || loading}
            className="bg-teal-700 hover:bg-teal-800 text-white"
          >
            {saving ? "Saving…" : structureId ? "Save changes" : "Create structure"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
