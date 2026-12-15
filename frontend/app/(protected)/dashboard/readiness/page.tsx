"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  Check,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import api from "@/utils/api";

type ApiRow = Record<string, unknown>;

type TermRow = {
  id?: string | number;
  name?: string;
  is_current?: boolean;
  start_date?: string;
  end_date?: string;
};

type AcademicYearRow = {
  id?: string | number;
  name?: string;
  is_active?: boolean;
  terms?: TermRow[];
};

type GradeRow = {
  id: string | number;
  curriculum?: string | number | null;
  sections?: Array<{ is_active?: boolean }>;
  section_count?: number;
};

type FeeCategoryRow = { is_active?: boolean };
type FeeItemRow = { is_active?: boolean };
type FeeStructureRow = {
  is_active?: boolean;
  academic_year?: string;
  period_name?: string;
  grade_level?: string | number | { id?: string | number } | null;
};
type UserRow = {
  id?: string | number;
  is_active?: boolean;
};
type PulseRow = {
  admissions?: Record<string, number | undefined>;
};

type ReadinessData = {
  years: AcademicYearRow[];
  grades: GradeRow[];
  categories: FeeCategoryRow[];
  items: FeeItemRow[];
  structures: FeeStructureRow[];
  users: UserRow[] | null;
  usersError: string | null;
  pulse: PulseRow;
};

function asRows<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === "object") {
    const body = data as ApiRow;
    if (Array.isArray(body.results)) return body.results as T[];
    if (Array.isArray(body.data)) return body.data as T[];
  }
  return [];
}

function errorMessage(error: unknown): string {
  if (error && typeof error === "object") {
    const response = (error as { response?: { data?: { detail?: string } } }).response;
    if (response?.data?.detail) return response.data.detail;
    const message = (error as { message?: string }).message;
    if (message) return message;
  }
  return "Could not verify staff access.";
}

async function fetchReadiness(schoolId: string): Promise<ReadinessData> {
  const headers = { "X-School-ID": schoolId };
  const [years, grades, categories, items, structures, pulse, usersResult] =
    await Promise.all([
      api.get("/academics/academic-years/", { headers }),
      api.get("/academics/grade-levels/", { headers }),
      api.get("/finance/categories/", { headers }),
      api.get("/finance/items/", { headers }),
      api.get("/finance/structures/", { headers }),
      api.get("/schools/pulse/", { headers }),
      api
        .get(`/accounts/schools/${schoolId}/users/`, { headers })
        .then((response) => ({ users: asRows<UserRow>(response.data), error: null }))
        .catch((error: unknown) => ({ users: null, error: errorMessage(error) })),
    ]);

  return {
    years: asRows<AcademicYearRow>(years.data),
    grades: asRows<GradeRow>(grades.data),
    categories: asRows<FeeCategoryRow>(categories.data),
    items: asRows<FeeItemRow>(items.data),
    structures: asRows<FeeStructureRow>(structures.data),
    users: usersResult.users,
    usersError: usersResult.error,
    pulse: pulse.data as PulseRow,
  };
}

type CheckState = "ready" | "attention" | "optional" | "unknown";

type CheckItem = {
  label: string;
  detail: string;
  href?: string;
  action?: string;
  state: CheckState;
};

const STATE_STYLES: Record<CheckState, string> = {
  ready: "border-teal-100 bg-teal-50/70 text-teal-800",
  attention: "border-amber-200 bg-amber-50/80 text-amber-900",
  optional: "border-slate-200 bg-slate-50 text-slate-600",
  unknown: "border-orange-200 bg-orange-50 text-orange-900",
};

function CheckRow({ item }: { item: CheckItem }) {
  const Icon =
    item.state === "ready"
      ? CheckCircle2
      : item.state === "optional"
        ? Sparkles
        : AlertCircle;

  const content = (
    <div
      className={`flex items-start gap-3 rounded-xl border p-3 ${STATE_STYLES[item.state]}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-slate-900">{item.label}</p>
        <p className="mt-0.5 text-xs leading-5 text-slate-600">{item.detail}</p>
      </div>
      {item.href && (
        <span className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-primary">
          {item.action || "Set up"} <ArrowRight className="h-3.5 w-3.5" />
        </span>
      )}
    </div>
  );

  return item.href ? (
    <Link href={item.href} className="block rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
      {content}
    </Link>
  ) : (
    content
  );
}

function Phase({
  number,
  title,
  description,
  items,
  manual = false,
}: {
  number: string;
  title: string;
  description: string;
  items: CheckItem[];
  manual?: boolean;
}) {
  const requiredItems = items.filter((item) => item.state !== "optional");
  const readyCount = requiredItems.filter((item) => item.state === "ready").length;

  return (
    <Card className="overflow-hidden rounded-2xl border-slate-200 shadow-sm">
      <CardContent className="p-0">
        <div className="flex flex-col gap-3 border-b bg-white px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-sm font-bold text-primary">
              {number}
            </span>
            <div>
              <h2 className="font-semibold text-slate-900">{title}</h2>
              <p className="mt-0.5 text-xs text-slate-500">{description}</p>
            </div>
          </div>
          <span className="w-fit rounded-full border px-2.5 py-1 text-xs font-semibold text-slate-600">
            {manual
              ? "Staff verification"
              : `${readyCount}/${requiredItems.length} ready`}
          </span>
        </div>
        <div className="space-y-2.5 bg-slate-50/60 p-4 sm:p-5">
          {items.map((item) => (
            <CheckRow key={item.label} item={item} />
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export default function SchoolReadinessPage() {
  const { currentSchool, loading: schoolLoading } = useCurrentSchool();
  const { user } = useCurrentUser();
  const schoolId = currentSchool?.id;

  const readinessQuery = useQuery({
    queryKey: ["school-readiness", schoolId],
    queryFn: () => fetchReadiness(schoolId!),
    enabled: Boolean(schoolId),
    staleTime: 60_000,
  });

  if (schoolLoading || (!schoolId && readinessQuery.isLoading)) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading school…
      </div>
    );
  }

  if (!schoolId) {
    return (
      <div className="mx-auto max-w-3xl rounded-2xl border bg-white p-8 text-center">
        <h1 className="text-xl font-bold text-slate-900">Select a school first</h1>
        <p className="mt-2 text-sm text-slate-500">
          School readiness is checked separately for each school.
        </p>
      </div>
    );
  }

  if (readinessQuery.isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" /> Checking live school setup…
      </div>
    );
  }

  if (readinessQuery.isError || !readinessQuery.data) {
    return (
      <div className="mx-auto max-w-3xl rounded-2xl border border-red-200 bg-red-50 p-6">
        <h1 className="font-semibold text-red-900">Could not load readiness checks</h1>
        <p className="mt-1 text-sm text-red-800">
          {errorMessage(readinessQuery.error)}
        </p>
        <Button
          variant="outline"
          size="sm"
          className="mt-4"
          onClick={() => void readinessQuery.refetch()}
        >
          <RefreshCw className="mr-2 h-4 w-4" /> Try again
        </Button>
      </div>
    );
  }

  const data = readinessQuery.data;
  const school = currentSchool;
  const ownerId = String(school?.owner || "");
  const isOwnerSignedIn = Boolean(user?.id && ownerId && String(user.id) === ownerId);
  const enabledModules = new Set((school?.modules || []).map((module) => module.code.toLowerCase()));
  const requiredModules = ["admissions", "students", "finance", "academics"];
  const allCoreModulesEnabled = requiredModules.every((module) => enabledModules.has(module));
  const schoolDetailsComplete = Boolean(
    school?.name &&
      school?.country &&
      school?.currency &&
      (school?.phone || school?.email)
  );

  const activeYear = data.years.find((year) => year.is_active);
  const yearTerms = activeYear?.terms || [];
  const today = new Date().toISOString().slice(0, 10);
  const currentTerm =
    yearTerms.find((term) => term.is_current) ||
    yearTerms.find(
      (term) =>
        Boolean(term.start_date && term.end_date) &&
        term.start_date! <= today &&
        term.end_date! >= today
    );
  const grades = data.grades;
  const gradedCurriculumCount = grades.filter((grade) => grade.curriculum).length;
  const gradesWithSections = grades.filter((grade) => {
    if (Array.isArray(grade.sections)) {
      return grade.sections.some((section) => section.is_active !== false);
    }
    return Number(grade.section_count || 0) > 0;
  }).length;

  const activeCategories = data.categories.filter((category) => category.is_active !== false);
  const activeItems = data.items.filter((item) => item.is_active !== false);
  const activeStructures = data.structures.filter((structure) => structure.is_active !== false);
  const activeYearName = activeYear ? String(activeYear.name) : "";
  const currentTermName = currentTerm ? String(currentTerm.name) : "";
  const structuresForPeriod = activeStructures.filter(
    (structure) =>
      String(structure.academic_year) === activeYearName &&
      String(structure.period_name || "").toLowerCase() === currentTermName.toLowerCase()
  );
  const coveredGradeIds = new Set(
    structuresForPeriod
      .map((structure) => {
        const grade = structure.grade_level;
        if (grade && typeof grade === "object") return String(grade.id || "");
        return String(grade || "");
      })
      .filter(Boolean)
  );
  const coveredGrades = grades.filter((grade) => coveredGradeIds.has(String(grade.id))).length;

  const activeStaffCount = data.users?.filter(
    (member) =>
      String(member.id) !== ownerId &&
      member.is_active !== false
  ).length;

  const applicationCounts = data.pulse?.admissions || {};
  const applicationCount = ["draft", "submitted", "under_review", "accepted", "enrolled"]
    .map((key) => Number(applicationCounts[key] || 0))
    .reduce((sum, count) => sum + count, 0);

  const format = school?.admission_number_format || "";
  const prefixValid =
    !["PREFIX_SEQ", "PREFIX_YEAR_SEQ"].includes(format) ||
    Boolean(school?.admission_prefix?.trim());
  const numberPolicyValid = Boolean(format && prefixValid);
  const admissionAmount = Number(school?.admission_fee_amount || 0);
  const feePolicyValid =
    admissionAmount >= 0 &&
    (!school?.require_admission_fee_before_enroll || admissionAmount > 0) &&
    (!school?.interview_fee_enabled || Number(school?.interview_fee_amount || 0) > 0);
  const hasPaymentInstructions = Boolean(
    school?.payment_instructions ||
      school?.bank_name ||
      school?.bank_account_number ||
      school?.paybill_number
  );

  const phaseItems: CheckItem[][] = [
    [
      {
        label: "Owner account and school are available",
        detail: isOwnerSignedIn
          ? "The school owner is signed in and the school is selected."
          : "School is selected. Confirm the owner account can sign in.",
        state: isOwnerSignedIn ? "ready" : "attention",
        href: "/dashboard/settings/school/basic-info",
      },
      {
        label: "School identity and contact details",
        detail: schoolDetailsComplete
          ? `${school?.name} · ${school?.country} · ${school?.currency}`
          : "Add the school name, country, currency, and at least one contact method.",
        state: schoolDetailsComplete ? "ready" : "attention",
        href: "/dashboard/settings/school/basic-info",
      },
      {
        label: "Admissions, Students, Finance, and Academics modules",
        detail: allCoreModulesEnabled
          ? "All four core modules are enabled."
          : "Enable each core module before starting intake.",
        state: allCoreModulesEnabled ? "ready" : "attention",
        href: "/dashboard/settings/modules",
      },
      {
        label: "School logo",
        detail: school?.logo ? "A school logo is set." : "Optional: add a logo for receipts and letters.",
        state: "optional",
        href: "/dashboard/settings/school/branding",
        action: "Add logo",
      },
    ],
    [
      {
        label: "Curriculum and grade levels",
        detail:
          grades.length > 0 && gradedCurriculumCount === grades.length
            ? `${grades.length} grade levels are linked to a curriculum.`
            : `${gradedCurriculumCount}/${grades.length} grade levels have a curriculum. Adopt a curriculum and add the grades you need.`,
        state:
          grades.length > 0 && gradedCurriculumCount === grades.length
            ? "ready"
            : "attention",
        href: "/dashboard/modules/academics",
      },
      {
        label: "Academic year and current term",
        detail: activeYear
          ? currentTerm
            ? `${activeYear.name} · ${currentTerm.name}`
            : `${activeYear.name} is active, but no current term is identified by its dates or current flag.`
          : "Create and activate the academic year for this intake.",
        state: activeYear && currentTerm ? "ready" : "attention",
        href: "/dashboard/modules/academics",
      },
      {
        label: "At least one active class per grade",
        detail: `${gradesWithSections}/${grades.length} grade levels have an active class or section.`,
        state: grades.length > 0 && gradesWithSections === grades.length ? "ready" : "attention",
        href: "/dashboard/modules/academics",
      },
      {
        label: "Core subjects",
        detail: "Subjects are optional before the first enrollment wave; add them before setting up exams or timetables.",
        state: "optional",
        href: "/dashboard/modules/academics",
        action: "Add subjects",
      },
    ],
    [
      {
        label: "Admission number format",
        detail: numberPolicyValid
          ? `Format: ${format}${school?.admission_prefix ? ` · Prefix: ${school.admission_prefix}` : ""}. Keep it stable during intake.`
          : "Choose a number format and provide a prefix if required.",
        state: numberPolicyValid ? "ready" : "attention",
        href: "/dashboard/settings/school/admission-numbers",
      },
      {
        label: "Interview and admission fee policy",
        detail: feePolicyValid
          ? `Interview fee ${school?.interview_fee_enabled ? `enabled (${school.interview_fee_amount})` : "off"} · admission fee ${admissionAmount}.`
          : "Review fee amounts and ensure a required admission fee is greater than zero.",
        state: feePolicyValid ? "ready" : "attention",
        href: "/dashboard/settings/school/admission-numbers",
      },
      {
        label: "Payment instructions",
        detail: hasPaymentInstructions
          ? "Bank, paybill, or payment instructions are available."
          : "Add a bank account, paybill number, or clear payment instructions for parents.",
        state: hasPaymentInstructions ? "ready" : "attention",
        href: "/dashboard/settings/school/basic-info",
      },
      {
        label: "Draft application smoke test",
        detail:
          Number(applicationCounts.draft || 0) > 0
            ? `${applicationCounts.draft} draft application(s) found. Review the form and status flow before publishing.`
            : "Create one draft application and confirm the form and status flow before marketing.",
        state: Number(applicationCounts.draft || 0) > 0 ? "ready" : "attention",
        href: "/dashboard/modules/admissions",
        action: "Open admissions",
      },
    ],
    [
      {
        label: "Fee categories and fee items",
        detail: `${activeCategories.length} active categories · ${activeItems.length} active fee items.`,
        state:
          activeCategories.length > 0 && activeItems.length > 0
            ? "ready"
            : "attention",
        href: "/dashboard/modules/finance",
      },
      {
        label: "Active fee structure for every grade, year, and term",
        detail:
          activeYear && currentTerm
            ? `${coveredGrades}/${grades.length} grades have an active structure for ${activeYear.name} · ${currentTerm.name}.`
            : "An active academic year and current term are needed to verify fee structure coverage.",
        state:
          grades.length > 0 &&
          activeYear &&
          currentTerm &&
          coveredGrades === grades.length
            ? "ready"
            : "attention",
        href: "/dashboard/modules/finance/fee-structures",
        action: "Review structures",
      },
      {
        label: "Clearance can find the current structure",
        detail:
          coveredGrades === grades.length && grades.length > 0
            ? "Structures match all grades for the identified year and term; confirm one in Clearance."
            : "Resolve the missing grade/year/term structures, then test one grade in Clearance.",
        state: coveredGrades === grades.length && grades.length > 0 ? "ready" : "attention",
        href: "/dashboard/modules/finance/clearance",
        action: "Open clearance",
      },
    ],
    [
      {
        label: "At least one active non-owner staff account",
        detail:
          data.usersError
            ? `Could not verify staff access: ${data.usersError}`
            : activeStaffCount && activeStaffCount > 0
              ? `${activeStaffCount} active non-owner account(s) found. Confirm their roles match daily responsibilities.`
              : "Invite a bursar, secretary, or admissions clerk and assign only the access they need.",
        state: data.usersError
          ? "unknown"
          : activeStaffCount && activeStaffCount > 0
            ? "ready"
            : "attention",
        href: "/dashboard/settings/users",
        action: "Manage users",
      },
      {
        label: "Parent portal and extra campuses",
        detail: "Optional: enable the parent portal when you are ready to invite families. Add campuses only as needed.",
        state: "optional",
        href: "/dashboard/settings/modules",
      },
    ],
  ];

  const requiredChecks = phaseItems.flat().filter((item) => item.state !== "optional");
  const requiredReady = requiredChecks.filter((item) => item.state === "ready").length;
  const readinessPercent = requiredChecks.length
    ? Math.round((requiredReady / requiredChecks.length) * 100)
    : 0;
  const hasBlockingChecks = requiredChecks.some((item) => item.state !== "ready");

  const manualSteps: CheckItem[] = [
    {
      label: "Create a pilot application",
      detail: applicationCount > 0 ? `${applicationCount} application(s) exist; use a clearly identified pilot record.` : "Use a clearly identified fictitious or pilot learner.",
      href: "/dashboard/modules/admissions",
      action: "Admissions",
      state: "unknown",
    },
    {
      label: "Record interview and admission charges as applicable",
      detail: "Use the configured policy; verify payment, waiver, or not-applicable behavior.",
      href: "/dashboard/modules/admissions",
      action: "Review application",
      state: "unknown",
    },
    {
      label: "Accept the offer and enroll",
      detail: "Confirm the admission number is generated in the expected format.",
      href: "/dashboard/modules/admissions",
      action: "Admissions",
      state: "unknown",
    },
    {
      label: "Check clearance and record a payment",
      detail: "Verify the correct structure, opening balance, receipt, and updated balance.",
      href: "/dashboard/modules/finance/clearance",
      action: "Clearance",
      state: "unknown",
    },
    {
      label: "Verify student status and continuing intake",
      detail: "Confirm the learner appears under Students with the intended status; test Add continuing student if used.",
      href: "/dashboard/modules/students",
      action: "Students",
      state: "unknown",
    },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-teal-800 via-teal-700 to-amber-700 p-6 text-white shadow-lg sm:p-8">
        <div className="absolute -right-10 -top-20 h-64 w-64 rounded-full bg-white/10" />
        <div className="relative flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
          <div className="max-w-2xl">
            <p className="flex items-center gap-2 text-sm font-semibold text-teal-100">
              <ClipboardCheck className="h-4 w-4" /> Before student onboarding
            </p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight">School readiness</h1>
            <p className="mt-2 text-sm leading-6 text-teal-50">
              Prepare {school?.name || "your school"} in order. Checks below use live school,
              academics, admissions, finance, and staff data. Complete a human-verified
              pilot before sharing the application link.
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-3 rounded-2xl bg-white/15 px-4 py-3">
            <div>
              <p className="text-xs font-medium text-teal-50">Configuration checks</p>
              <p className="text-2xl font-bold">{readinessPercent}%</p>
            </div>
            <div className="h-12 w-12 rounded-full border-4 border-white/30 p-1">
              <div
                className="h-full rounded-full bg-white transition-all"
                style={{ clipPath: `inset(${100 - readinessPercent}% 0 0 0)` }}
              />
            </div>
          </div>
        </div>
        <div className="relative mt-5 flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">
            {requiredReady} of {requiredChecks.length} required checks ready
          </span>
          {activeYear && (
            <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">
              {activeYear.name}{currentTerm ? ` · ${currentTerm.name}` : " · no current term"}
            </span>
          )}
          <Button
            variant="secondary"
            size="sm"
            className="ml-auto bg-white text-teal-900 hover:bg-teal-50"
            onClick={() => void readinessQuery.refetch()}
            disabled={readinessQuery.isFetching}
          >
            <RefreshCw className={`mr-2 h-4 w-4 ${readinessQuery.isFetching ? "animate-spin" : ""}`} />
            Refresh checks
          </Button>
        </div>
      </section>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className={`rounded-2xl border p-4 ${hasBlockingChecks ? "border-amber-200 bg-amber-50" : "border-teal-200 bg-teal-50"}`}>
          <div className="flex items-start gap-3">
            {hasBlockingChecks ? (
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
            ) : (
              <Check className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" />
            )}
            <div>
              <p className="text-sm font-semibold text-slate-900">
                {hasBlockingChecks ? "Configuration still has gaps" : "Configuration checks look good"}
              </p>
              <p className="mt-1 text-xs leading-5 text-slate-600">
                {hasBlockingChecks
                  ? "Follow the phases below and resolve each required item before moving to the pilot."
                  : "Complete the operational dry run below before opening admissions to families."}
              </p>
            </div>
          </div>
        </div>
        <Link
          href="/dashboard/modules/admissions"
          className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 transition hover:border-primary/40 hover:shadow-sm"
        >
          <div>
            <p className="text-sm font-semibold text-slate-900">Do not publish applications yet</p>
            <p className="mt-1 text-xs text-slate-500">
              Finish academic structure, admission policy, fee structures, staff access, and the pilot first.
            </p>
          </div>
          <ExternalLink className="h-4 w-4 shrink-0 text-primary" />
        </Link>
      </div>

      <div className="grid gap-4">
        <Phase
          number="0"
          title="Account and school shell"
          description="One-time setup: school identity, core modules, and optional branding."
          items={phaseItems[0]}
        />
        <Phase
          number="1"
          title="Academic structure"
          description="The foundation for classes, admissions placement, and term fee structures."
          items={phaseItems[1]}
        />
        <Phase
          number="2"
          title="Admission and interview policy"
          description="Set stable admission numbers, fee rules, payment instructions, and test the application form."
          items={phaseItems[2]}
        />
        <Phase
          number="3"
          title="Finance structure"
          description="Clearance needs active fee items and a structure for each grade in the current year and term."
          items={phaseItems[3]}
        />
        <Phase
          number="4"
          title="People and access"
          description="Give the office the access it needs without making every staff member an administrator."
          items={phaseItems[4]}
        />
        <Phase
          number="5"
          title="Operational dry run"
          description="Run one fictitious or real pilot learner through admissions, enrollment, clearance, and payment."
          items={manualSteps}
          manual
        />
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex items-start gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-100 text-amber-800">
            <Sparkles className="h-4 w-4" />
          </span>
          <div className="flex-1">
            <h2 className="font-semibold text-slate-900">Phase 6 · Open the gates</h2>
            <p className="mt-1 text-sm text-slate-600">
              When every required check passes and the pilot works end to end, train the
              office on admissions statuses, clearance, and receipts, then share the
              application link. Timetables, attendance, and library resources can follow.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link href="/dashboard/modules/admissions">
                <Button size="sm">
                  Open admissions <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </Link>
              <Link href="/dashboard/modules/finance/clearance">
                <Button size="sm" variant="outline">Open clearance</Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      <p className="pb-2 text-center text-xs text-slate-500">
        Live checks refresh when you revisit this page. The pilot run is deliberately
        left for staff to verify; unrelated records cannot prove that the full path worked.
      </p>
    </div>
  );
}
