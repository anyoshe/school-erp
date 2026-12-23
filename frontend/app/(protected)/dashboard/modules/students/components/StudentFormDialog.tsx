"use client";

import { useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { toast } from "sonner";
import api from "@/utils/api";
import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";
import { studentService } from "../services/studentService";
import { Student } from "../types/student";

const studentSchema = z.object({
  first_name: z.string().min(1, "First name is required"),
  middle_name: z.string().optional(),
  last_name: z.string().min(1, "Last name is required"),
  preferred_name: z.string().optional(),
  gender: z.string().min(1, "Gender is required"),
  date_of_birth: z.string().min(1, "Date of birth is required"),
  nationality: z.string().optional(),
  religion: z.string().optional(),
  address: z.string().optional(),
  region: z.string().optional(),
  district: z.string().optional(),
  section: z.string().optional(),
  stream: z.string().optional(),
  learner_id: z.string().optional(),
  birth_certificate_number: z.string().trim().min(1, "Birth certificate number is required"),
  passport_number: z.string().optional(),
  current_class: z.string().min(1, "Class / grade is required"),
  boarding_status: z.string().min(1, "Boarding status is required"),
  house: z.string().optional(),
  dorm_room: z.string().optional(),
  vaccination_status: z.string().optional(),
  blood_group: z.string().optional(),
  allergies: z.string().optional(),
  chronic_conditions: z.string().optional(),
  disability: z.string().optional(),
  special_needs: z.string().optional(),
  emergency_name: z.string().optional(),
  emergency_phone: z.string().optional(),
  emergency_relation: z.string().optional(),
  notes: z.string().optional(),
  status: z.string().optional(),
  primary_guardian_name: z.string().min(1, "Guardian name is required"),
  primary_guardian_phone: z.string().min(1, "Guardian phone is required"),
  primary_guardian_email: z.string().optional(),
  primary_guardian_relationship: z.string().min(1, "Relationship is required"),
  primary_guardian_id_number: z.string().optional(),
  // Continuing / mid-term finance (required on create — checked in submit)
  fee_structure_id: z.string().optional(),
  amount_paid: z.string().optional(),
});

type StudentFormValues = z.infer<typeof studentSchema>;

function RequiredLabel({ children }: { children: string }) {
  return (
    <>
      {children}
      <span className="ml-1 text-destructive" aria-hidden="true">*</span>
    </>
  );
}

function academicYearLabel(value: unknown): string {
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (value && typeof value === "object") {
    const year = value as Record<string, unknown>;
    const label = year.name ?? year.label ?? year.year;
    return typeof label === "string" || typeof label === "number" ? String(label) : "";
  }
  return "";
}

function gradeLevelId(structure: any): string {
  const grade = structure?.grade_level;
  return String(
    (grade && typeof grade === "object" ? grade.id : grade) ??
      structure?.grade_level_id ??
      ""
  );
}

function apiErrorText(value: unknown): string {
  if (Array.isArray(value)) return value.map(apiErrorText).filter(Boolean).join(", ");
  if (value && typeof value === "object") {
    return Object.values(value).map(apiErrorText).filter(Boolean).join(", ");
  }
  return String(value ?? "");
}

function apiErrorMessage(error: unknown, fallback: string): string {
  const detail = (
    error as { response?: { data?: { detail?: unknown } } } | null
  )?.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}

function asList(data: any): any[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  if (Array.isArray(data?.data)) return data.data;
  return [];
}

function mapStudentToForm(s: any): StudentFormValues {
  const primary =
    (Array.isArray(s?.guardians) &&
      (s.guardians.find((g: any) => g.is_primary) || s.guardians[0])) ||
    null;
  const classId =
    typeof s?.current_class === "object" && s?.current_class
      ? String(s.current_class.id)
      : s?.current_class
        ? String(s.current_class)
        : "";

  return {
    first_name: s?.first_name || "",
    middle_name: s?.middle_name || "",
    last_name: s?.last_name || "",
    preferred_name: s?.preferred_name || "",
    gender: s?.gender || "",
    date_of_birth: s?.date_of_birth ? String(s.date_of_birth).slice(0, 10) : "",
    nationality: s?.nationality || "",
    religion: s?.religion || "",
    address: s?.address || "",
    region: s?.region || s?.county || "",
    district: s?.district || s?.sub_county || "",
    section:
      typeof s?.section === "object" && s?.section
        ? String(s.section.id || "")
        : s?.section
          ? String(s.section)
          : "",
    stream:
      typeof s?.stream === "object" && s?.stream
        ? String(s.stream.id || "")
        : s?.stream ? String(s.stream) : "",
    learner_id: s?.learner_id || "",
    birth_certificate_number: s?.birth_certificate_number || "",
    passport_number: s?.passport_number || "",
    current_class: classId,
    boarding_status: s?.boarding_status || "DAY",
    house: s?.house || "",
    dorm_room: s?.dorm_room || "",
    vaccination_status: s?.vaccination_status || "UNKNOWN",
    blood_group: s?.blood_group || "",
    allergies: s?.allergies || "",
    chronic_conditions: s?.chronic_conditions || "",
    disability: s?.disability || "",
    special_needs: s?.special_needs || s?.special_needs_category || "",
    emergency_name: s?.emergency_name || "",
    emergency_phone: s?.emergency_phone || "",
    emergency_relation: s?.emergency_relation || "",
    notes: s?.notes || "",
    status: s?.status || "ACTIVE",
    primary_guardian_name: primary?.full_name || "",
    primary_guardian_phone: primary?.phone || "",
    primary_guardian_email: primary?.email || "",
    primary_guardian_relationship: primary?.relationship || "GUARDIAN",
    primary_guardian_id_number: primary?.id_number || "",
    fee_structure_id: "",
    amount_paid: "",
  };
}

interface StudentFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  student?: Student;
  onSuccess: () => void;
}

export default function StudentFormDialog({
  open,
  onOpenChange,
  student,
  onSuccess,
}: StudentFormDialogProps) {
  const isEdit = !!student?.id;
  const { currentSchool } = useCurrentSchool();
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [admissionNumber, setAdmissionNumber] = useState("");
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [grades, setGrades] = useState<any[]>([]);
  const [sections, setSections] = useState<any[]>([]);
  const [streams, setStreams] = useState<any[]>([]);
  const [structures, setStructures] = useState<any[]>([]);
  const [optionsLoading, setOptionsLoading] = useState(false);
  const [optionsError, setOptionsError] = useState("");
  const [sectionsLoading, setSectionsLoading] = useState(false);
  const [sectionsError, setSectionsError] = useState("");
  const [streamsLoading, setStreamsLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const form = useForm<StudentFormValues>({
    resolver: zodResolver(studentSchema),
    defaultValues: mapStudentToForm({}),
  });

  const selectedClass = form.watch("current_class");
  const feeStructureId = form.watch("fee_structure_id");
  const amountPaidStr = form.watch("amount_paid");

  const selectedStructure = useMemo(
    () =>
      structures.find(
        (s) =>
          String(s.id) === String(feeStructureId) &&
          gradeLevelId(s) === String(selectedClass || "")
      ),
    [structures, feeStructureId, selectedClass]
  );
  const matchingStructures = useMemo(
    () =>
      structures.filter(
        (s) => s.is_active !== false && gradeLevelId(s) === String(selectedClass || "")
      ),
    [structures, selectedClass]
  );

  const structureTotal = useMemo(() => {
    if (!selectedStructure) return 0;
    if (selectedStructure.mandatory_total != null) return Number(selectedStructure.mandatory_total) || 0;
    if (selectedStructure.total_amount != null) return Number(selectedStructure.total_amount) || 0;
    const items = selectedStructure.items || selectedStructure.lines || [];
    return items.reduce((sum: number, it: any) => sum + (Number(it.amount) || 0), 0);
  }, [selectedStructure]);

  const amountPaidNum = Number(String(amountPaidStr || "0").replace(/,/g, "")) || 0;
  const estimatedBalance = Math.max(0, structureTotal - amountPaidNum);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setOptionsLoading(true);
    setOptionsError("");
    (async () => {
      try {
        const [gRes, sRes] = await Promise.all([
          api.get("/academics/grade-levels/"),
          api.get("/finance/structures/", {
            params: { is_active: true, include_mandatory_total: "1" },
          }),
        ]);
        if (cancelled) return;
        setGrades(asList(gRes.data));
        setStructures(asList(sRes.data));
      } catch (error) {
        if (!cancelled) {
          setOptionsError(
            apiErrorMessage(error, "Could not load grades and fee structures. Try again.")
          );
        }
      } finally {
        if (!cancelled) setOptionsLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open]);

  useEffect(() => {
    if (!isEdit) {
      form.setValue("section", "");
      form.setValue("stream", "");
    }
    if (!open || !selectedClass) {
      setSections([]);
      setStreams([]);
      setSectionsError("");
      return;
    }
    let cancelled = false;
    setSectionsLoading(true);
    setStreamsLoading(true);
    setSectionsError("");
    api
      .get("/academics/sections/", { params: { grade_level: selectedClass } })
      .then(({ data }) => {
        if (cancelled) return;
        const list = asList(data).filter((section) => section.is_active !== false);
        setSections(list);
        // Preload: auto-select the grade's active educational section
        if (!isEdit && list.length === 1) {
          form.setValue("section", String(list[0].id));
        } else if (!isEdit && list.length > 1 && !form.getValues("section")) {
          form.setValue("section", String(list[0].id));
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setSections([]);
          setSectionsError(apiErrorMessage(error, "Could not load sections for this class."));
        }
      })
      .finally(() => {
        if (!cancelled) setSectionsLoading(false);
      });
    api.get("/academics/streams/", { params: { grade_level: selectedClass } })
      .then(({ data }) => {
        if (cancelled) return;
        const list = asList(data).filter((stream) => stream.is_active !== false);
        setStreams(list);
        if (!isEdit && list.length === 1) {
          form.setValue("stream", String(list[0].id));
        }
      })
      .catch(() => { if (!cancelled) setStreams([]); })
      .finally(() => { if (!cancelled) setStreamsLoading(false); });
    return () => {
      cancelled = true;
    };
  }, [open, selectedClass, isEdit, form]);

  // Auto-select only when the class has exactly one active fee structure.
  useEffect(() => {
    if (isEdit || !selectedClass || optionsLoading) return;
    const currentId = form.getValues("fee_structure_id");
    const currentMatchesClass = matchingStructures.some(
      (structure) => String(structure.id) === String(currentId)
    );
    if (currentMatchesClass) return;
    form.setValue("fee_structure_id", "");
    if (matchingStructures.length === 1) {
      form.setValue("fee_structure_id", String(matchingStructures[0].id));
    }
  }, [selectedClass, matchingStructures, isEdit, form, optionsLoading]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      if (isEdit && student?.id) {
        setLoadingDetail(true);
        try {
          const full = await studentService.getById(String(student.id), {
            expand: "guardians,current_class",
          } as any);
          if (cancelled) return;
          form.reset(mapStudentToForm(full));
          setAdmissionNumber((full as any)?.admission_number || "");
          const url =
            (full as any)?.photo_url ||
            (typeof (full as any)?.photo === "string" ? (full as any).photo : null);
          setPhotoPreview(url);
        } catch {
          form.reset(mapStudentToForm(student));
          setAdmissionNumber((student as any)?.admission_number || "");
        } finally {
          if (!cancelled) setLoadingDetail(false);
        }
      } else {
        form.reset(mapStudentToForm({}));
        setAdmissionNumber("");
        setPhotoPreview(null);
        setPhotoFile(null);
        setLoadingDetail(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, isEdit, student?.id]);

  const onSubmit = async (values: StudentFormValues) => {
    setSaving(true);
    try {
      if (!isEdit) {
        const requiredFields: [keyof StudentFormValues, string][] = [
          ["nationality", "Nationality"],
          ["current_class", "Class / grade"],
          ["section", "Section"],
          ["vaccination_status", "Vaccination status"],
          ["primary_guardian_name", "Guardian name"],
          ["primary_guardian_phone", "Guardian phone"],
          ["primary_guardian_id_number", "Guardian ID / passport"],
          ["fee_structure_id", "Fee structure"],
        ];
        if (values.boarding_status === "BOARDING") {
          requiredFields.push(["house", "House"], ["dorm_room", "Dorm room"]);
        }
        const missing = requiredFields.filter(([field]) => {
          const value = values[field];
          return typeof value !== "string" || !value.trim();
        });
        for (const [field, label] of missing) {
          form.setError(field, { message: `${label} is required` });
        }
        if (missing.length) {
          toast.error(`Complete required fields: ${missing.map(([, label]) => label).join(", ")}`);
          setSaving(false);
          return;
        }
      }
      const payload: Record<string, unknown> = {};
      const keys: (keyof StudentFormValues)[] = [
        "first_name",
        "last_name",
        "middle_name",
        "preferred_name",
        "gender",
        "date_of_birth",
        "nationality",
        "religion",
        "address",
        "region",
        "district",
        "section",
        "stream",
        "learner_id",
        "birth_certificate_number",
        "passport_number",
        "boarding_status",
        "house",
        "dorm_room",
        "vaccination_status",
        "blood_group",
        "allergies",
        "chronic_conditions",
        "disability",
        "special_needs",
        "emergency_name",
        "emergency_phone",
        "emergency_relation",
        "notes",
        "status",
        "primary_guardian_name",
        "primary_guardian_phone",
        "primary_guardian_email",
        "primary_guardian_relationship",
        "primary_guardian_id_number",
      ];
      for (const key of keys) {
        const value = values[key];
        if (value === undefined || value === null) continue;
        payload[key as string] = typeof value === "string" ? value.trim() : value;
      }
      if (values.current_class?.trim()) {
        payload.current_class = values.current_class.trim();
      } else if (isEdit) {
        payload.current_class = null;
      }

      if (!isEdit) {
        if (values.fee_structure_id) {
          const fsId = values.fee_structure_id.trim();
          // FeeStructure primary key is integer in backend
          payload.fee_structure_id = /^\d+$/.test(fsId) ? Number(fsId) : fsId;
        }
        payload.amount_paid = String(values.amount_paid || "0").replace(/,/g, "") || "0";
      }

      if (photoFile) {
        const fd = new FormData();
        Object.entries(payload).forEach(([k, v]) => {
          if (v !== undefined && v !== null) fd.append(k, String(v));
        });
        fd.append("photo", photoFile);
        if (isEdit) {
          await studentService.update(String(student!.id), fd as any);
          toast.success("Student updated");
        } else {
          const created = await studentService.create(fd as any);
          if (!created?.id) {
            throw new Error("Server did not return a student id — not saved");
          }
          const where =
            created.status === "PENDING_CLEARANCE"
              ? "Finance → Clearance"
              : "Students → Active";
          toast.success(
            `${created.first_name || "Student"} ${created.last_name || ""} · ${created.admission_number || ""} · ${(created as any).school_name || "saved"} → ${where}`.replace(/\s+/g, " ").trim()
          );
        }
      } else {
        if (isEdit) {
          await studentService.update(String(student!.id), payload);
          toast.success("Student updated");
        } else {
          const created = await studentService.create(payload);
          if (!created?.id) {
            throw new Error("Server did not return a student id — not saved");
          }
          const where =
            created.status === "PENDING_CLEARANCE"
              ? "Finance → Clearance"
              : "Students → Active";
          toast.success(
            `${created.first_name || "Student"} ${created.last_name || ""} · ${created.admission_number || ""} · ${(created as any).school_name || "saved"} → ${where}`.replace(/\s+/g, " ").trim()
          );
        }
      }
      onOpenChange(false);
      onSuccess();
    } catch (err: any) {
      const d = err?.response?.data;
      const fieldErrors =
        d && typeof d === "object" && !Array.isArray(d)
          ? Object.entries(d).map(([field, value]) => {
              const message = apiErrorText(value);
              if (field in studentSchema.shape) {
                form.setError(field as keyof StudentFormValues, { message });
              }
              return `${field.replaceAll("_", " ")}: ${message}`;
            })
          : [];
      const msg =
        (typeof d?.detail === "string" && d.detail) ||
        fieldErrors.filter((message) => !message.endsWith(": ")).join(" · ") ||
        err?.message ||
        "Could not save student";
      toast.error(String(msg));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="w-[calc(100%-1rem)] sm:max-w-2xl max-h-[92vh] flex flex-col gap-0 p-0 overflow-hidden">
        <DialogHeader className="px-6 pt-6 pb-3 shrink-0 border-b">
          <DialogTitle>{isEdit ? "Edit student" : "Add continuing student"}</DialogTitle>
          <DialogDescription>
            {isEdit
              ? "Update learner and guardian details."
              : "Register a continuing / mid-term learner. Complete the marked identity, placement, health, guardian and fee details. Academic year and term come from the selected fee structure; learners with a balance go to Finance → Clearance, otherwise Students → Active."}
          </DialogDescription>
        </DialogHeader>

        <div className="flex-1 min-h-0 overflow-y-auto px-6 py-4">
          {loadingDetail ? (
            <p className="text-sm text-muted-foreground py-8">Loading…</p>
          ) : (
            <Form {...form}>
              <form id="student-intake-form" onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
                <p className="text-xs text-muted-foreground">
                  Fields marked <span className="font-semibold text-destructive">*</span> are required.
                </p>
                {optionsError && (
                  <p role="alert" className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
                    {optionsError}
                  </p>
                )}
                {isEdit && admissionNumber && (
                  <div>
                    <label className="text-sm font-medium">Admission number</label>
                    <Input value={admissionNumber} disabled className="bg-slate-50 font-mono mt-1" />
                  </div>
                )}

                <section className="space-y-3">
                  <h3 className="text-sm font-semibold text-teal-900">Learner identity</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {(
                      [
                        ["first_name", "First name", undefined, true],
                        ["middle_name", "Middle name"],
                        ["last_name", "Last name", undefined, true],
                        ["preferred_name", "Preferred name"],
                        ["date_of_birth", "Date of birth", "date", true],
                        ["learner_id", "Learner ID / UPI (optional — auto if empty)"],
                        ["birth_certificate_number", "Birth certificate no.", undefined, true],
                        ["nationality", "Nationality", undefined, !isEdit],
                      ] as [keyof StudentFormValues, string, string?, boolean?][]
                    ).map(([name, label, type, required]) => (
                      <FormField
                        key={name}
                        control={form.control}
                        name={name}
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel>
                              {required ? <RequiredLabel>{label}</RequiredLabel> : label}
                            </FormLabel>
                            <FormControl>
                              <Input type={type || "text"} {...field} value={field.value || ""} />
                            </FormControl>
                            <FormMessage />
                          </FormItem>
                        )}
                      />
                    ))}
                    <FormField
                      control={form.control}
                      name="gender"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel><RequiredLabel>Gender</RequiredLabel></FormLabel>
                          <Select onValueChange={field.onChange} value={field.value || ""}>
                            <FormControl>
                              <SelectTrigger>
                                <SelectValue placeholder="Select" />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent>
                              <SelectItem value="MALE">Male</SelectItem>
                              <SelectItem value="FEMALE">Female</SelectItem>
                              <SelectItem value="OTHER">Other</SelectItem>
                            </SelectContent>
                          </Select>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                    <FormField
                      control={form.control}
                      name="boarding_status"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel><RequiredLabel>Boarding</RequiredLabel></FormLabel>
                          <Select onValueChange={field.onChange} value={field.value || "DAY"}>
                            <FormControl>
                              <SelectTrigger>
                                <SelectValue />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent>
                              <SelectItem value="DAY">Day</SelectItem>
                              <SelectItem value="BOARDING">Boarding</SelectItem>
                              <SelectItem value="MIXED">Mixed</SelectItem>
                            </SelectContent>
                          </Select>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  </div>
                </section>

                <section className="space-y-3">
                  <h3 className="text-sm font-semibold text-teal-900">Placement</h3>
                  <FormField
                    control={form.control}
                    name="current_class"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel><RequiredLabel>Class / grade</RequiredLabel></FormLabel>
                        <Select onValueChange={field.onChange} value={field.value || ""}>
                          <FormControl>
                            <SelectTrigger>
                              <SelectValue placeholder="Select grade" />
                            </SelectTrigger>
                          </FormControl>
                          <SelectContent>
                            {grades.map((g) => (
                              <SelectItem key={String(g.id)} value={String(g.id)}>
                                {g.name}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="section"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>{isEdit ? "Educational section" : <RequiredLabel>Educational section</RequiredLabel>}</FormLabel>
                        <Select
                          onValueChange={field.onChange}
                          value={field.value || ""}
                          disabled={!selectedClass || sectionsLoading || !!sectionsError}
                        >
                          <FormControl>
                            <SelectTrigger>
                              <SelectValue
                                placeholder={sectionsLoading ? "Loading sections…" : "Select section"}
                              />
                            </SelectTrigger>
                          </FormControl>
                          <SelectContent>
                            {sections.map((section) => (
                              <SelectItem key={String(section.id)} value={String(section.id)}>
                                {section.name}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <FormMessage />
                        {sectionsError ? (
                          <p role="alert" className="text-sm text-destructive">{sectionsError}</p>
                        ) : !sectionsLoading && selectedClass && sections.length === 0 ? (
                            <p className="text-xs text-muted-foreground">
                            No educational sections are configured for this grade. Add one in Academics before registering.
                          </p>
                        ) : null}
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="stream"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Stream (optional class group)</FormLabel>
                        <Select onValueChange={field.onChange} value={field.value || ""} disabled={!selectedClass || streamsLoading}>
                          <FormControl><SelectTrigger><SelectValue placeholder={streamsLoading ? "Loading streams…" : "Select stream (optional)"} /></SelectTrigger></FormControl>
                          <SelectContent>{streams.map((stream) => <SelectItem key={String(stream.id)} value={String(stream.id)}>{stream.name}</SelectItem>)}</SelectContent>
                        </Select>
                      </FormItem>
                    )}
                  />
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <FormField
                      control={form.control}
                      name="address"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Address</FormLabel>
                          <FormControl>
                            <Input {...field} value={field.value || ""} />
                          </FormControl>
                        </FormItem>
                      )}
                    />
                    <FormField
                      control={form.control}
                      name="region"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>County / region</FormLabel>
                          <FormControl>
                            <Input {...field} value={field.value || ""} />
                          </FormControl>
                        </FormItem>
                      )}
                    />
                    {form.watch("boarding_status") === "BOARDING" && (
                      <>
                        <FormField
                          control={form.control}
                          name="house"
                          render={({ field }) => (
                            <FormItem>
                              <FormLabel>
                                {isEdit ? "House" : <RequiredLabel>House</RequiredLabel>}
                              </FormLabel>
                              <FormControl>
                                <Input {...field} value={field.value || ""} />
                              </FormControl>
                              <FormMessage />
                            </FormItem>
                          )}
                        />
                        <FormField
                          control={form.control}
                          name="dorm_room"
                          render={({ field }) => (
                            <FormItem>
                              <FormLabel>
                                {isEdit ? "Dorm room" : <RequiredLabel>Dorm room</RequiredLabel>}
                              </FormLabel>
                              <FormControl>
                                <Input {...field} value={field.value || ""} />
                              </FormControl>
                              <FormMessage />
                            </FormItem>
                          )}
                        />
                      </>
                    )}
                  </div>
                </section>

                <section className="space-y-3">
                  <h3 className="text-sm font-semibold text-teal-900">
                    Primary guardian <span className="text-destructive" aria-hidden="true">*</span>
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {(
                      [
                        ["primary_guardian_name", "Full name", true],
                        ["primary_guardian_phone", "Phone", true],
                        ["primary_guardian_id_number", "ID / passport number", !isEdit],
                        ["primary_guardian_email", "Email"],
                      ] as [keyof StudentFormValues, string, boolean?][]
                    ).map(([name, label, required]) => (
                      <FormField
                        key={name}
                        control={form.control}
                        name={name}
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel>
                              {required ? <RequiredLabel>{label}</RequiredLabel> : label}
                            </FormLabel>
                            <FormControl>
                              <Input {...field} value={field.value || ""} />
                            </FormControl>
                            <FormMessage />
                          </FormItem>
                        )}
                      />
                    ))}
                    <FormField
                      control={form.control}
                      name="primary_guardian_relationship"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel><RequiredLabel>Relationship</RequiredLabel></FormLabel>
                          <Select onValueChange={field.onChange} value={field.value || "GUARDIAN"}>
                            <FormControl>
                              <SelectTrigger>
                                <SelectValue />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent>
                              <SelectItem value="FATHER">Father</SelectItem>
                              <SelectItem value="MOTHER">Mother</SelectItem>
                              <SelectItem value="GUARDIAN">Guardian</SelectItem>
                              <SelectItem value="OTHER">Other</SelectItem>
                            </SelectContent>
                          </Select>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  </div>
                </section>

                {!isEdit && (
                  <section className="space-y-3 rounded-lg border border-amber-200 bg-amber-50/50 p-4">
                    <h3 className="text-sm font-semibold text-amber-900">Fees (continuing / mid-term)</h3>
                    <p className="text-xs text-amber-800">
                      Select this term&apos;s fee structure and enter amount already paid. If a balance
                      remains after that payment, the learner goes to <strong>Finance → Clearance</strong>.
                      Zero balance → <strong>Active</strong> on the students list.
                      The academic year and term come from the selected fee structure.
                    </p>
                    <FormField
                      control={form.control}
                      name="fee_structure_id"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel><RequiredLabel>Fee structure</RequiredLabel></FormLabel>
                          <Select onValueChange={field.onChange} value={field.value || ""}>
                            <FormControl>
                              <SelectTrigger>
                                <SelectValue placeholder="Select structure for this class" />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent>
                              {matchingStructures.map((s) => (
                                <SelectItem key={String(s.id)} value={String(s.id)}>
                                  {s.name || s.title || `Structure #${s.id}`}
                                  {s.period_name ? ` · ${s.period_name}` : ""}
                                  {academicYearLabel(s.academic_year)
                                    ? ` · ${academicYearLabel(s.academic_year)}`
                                    : ""}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                          <FormMessage />
                          {!optionsLoading && selectedClass && matchingStructures.length === 0 && (
                            <p className="text-xs text-destructive">
                              No active fee structure is configured for this class. Add one in Finance before registering.
                            </p>
                          )}
                        </FormItem>
                      )}
                    />
                    <FormField
                      control={form.control}
                      name="amount_paid"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Amount already paid</FormLabel>
                          <FormControl>
                            <Input
                              type="number"
                              min={0}
                              step="0.01"
                              placeholder="0"
                              {...field}
                              value={field.value || ""}
                            />
                          </FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                    {selectedStructure && (
                      <div className="text-xs space-y-1 text-stone-700">
                        <p>
                          Structure total (est.):{" "}
                          <strong>
                            {currentSchool?.currency_symbol || "KSh"} {structureTotal.toLocaleString()}
                          </strong>
                        </p>
                        <p>
                          Estimated balance:{" "}
                          <strong>
                            {currentSchool?.currency_symbol || "KSh"} {estimatedBalance.toLocaleString()}
                          </strong>
                        </p>
                        <p className="text-muted-foreground">
                          Status after save:{" "}
                          {estimatedBalance > 0
                            ? "PENDING_CLEARANCE (Finance → Clearance)"
                            : "ACTIVE (Students list)"}
                        </p>
                      </div>
                    )}
                  </section>
                )}

                <section className="space-y-3">
                  <h3 className="text-sm font-semibold text-teal-900">Medical / notes (optional)</h3>
                  <FormField
                    control={form.control}
                    name="vaccination_status"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>
                          {isEdit ? "Vaccination status" : <RequiredLabel>Vaccination status</RequiredLabel>}
                        </FormLabel>
                        <Select onValueChange={field.onChange} value={field.value || ""}>
                          <FormControl>
                            <SelectTrigger>
                              <SelectValue placeholder="Select vaccination status" />
                            </SelectTrigger>
                          </FormControl>
                          <SelectContent>
                            <SelectItem value="UP_TO_DATE">Up to date</SelectItem>
                            <SelectItem value="PARTIAL">Partial</SelectItem>
                            <SelectItem value="NOT_IMMUNIZED">Not immunized</SelectItem>
                            <SelectItem value="UNKNOWN">Unknown</SelectItem>
                          </SelectContent>
                        </Select>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {(
                      [
                        ["blood_group", "Blood group"],
                        ["allergies", "Allergies"],
                        ["chronic_conditions", "Chronic conditions"],
                        ["special_needs", "Special needs"],
                      ] as [keyof StudentFormValues, string][]
                    ).map(([name, label]) => (
                      <FormField
                        key={name}
                        control={form.control}
                        name={name}
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel>{label}</FormLabel>
                            <FormControl>
                              <Input {...field} value={field.value || ""} />
                            </FormControl>
                          </FormItem>
                        )}
                      />
                    ))}
                  </div>
                  <FormField
                    control={form.control}
                    name="notes"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Notes</FormLabel>
                        <FormControl>
                          <Textarea {...field} value={field.value || ""} rows={2} />
                        </FormControl>
                      </FormItem>
                    )}
                  />
                  <div>
                    <label className="text-sm font-medium">Photo (optional)</label>
                    <Input
                      type="file"
                      accept="image/*"
                      className="mt-1"
                      onChange={(e) => {
                        const f = e.target.files?.[0] || null;
                        setPhotoFile(f);
                        if (f) setPhotoPreview(URL.createObjectURL(f));
                      }}
                    />
                    {photoPreview && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={photoPreview} alt="" className="mt-2 h-20 w-20 object-cover rounded-md border" />
                    )}
                  </div>
                </section>
              </form>
            </Form>
          )}
        </div>

        <div className="shrink-0 border-t bg-background px-6 py-4 flex gap-3">
          <Button type="button" variant="outline" className="flex-1" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="student-intake-form"
            className="flex-1"
            disabled={
              saving ||
              loadingDetail ||
              (!isEdit && (optionsLoading || !!optionsError))
            }
          >
            {saving ? "Saving…" : isEdit ? "Save changes" : "Register student"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
