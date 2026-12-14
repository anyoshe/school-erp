"use client";

import { useState, useEffect, ChangeEvent } from "react";
import { useRouter } from "next/navigation";
import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import axios from "axios";
import api from "@/utils/api";
import { resolveMediaUrl } from "@/utils/media";
import { toast } from "sonner";
import {
  Phone,
  Mail,
  MapPin,
  Upload,
  Building2,
  Save,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { School } from "@/types/school";
import { clearSchoolCache, removeActiveSchool } from "@/utils/auth";

// Sweet modern color palette
const colors = {
  primary: '#1E3A8A',      // Deep navy
  secondary: '#10B981',    // Emerald green
  accent: '#38BDF8',       // Sky blue
  background: '#F8FAFC',   // Very light slate
  surface: 'rgba(255, 255, 255, 0.7)', // Glassmorphism base
  textPrimary: '#0F172A',
  textMuted: '#64748B',
  danger: '#EF4444',
  warning: '#F59E0B',
  border: 'rgba(226, 232, 240, 0.8)',
};

const monthNames = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
];

const getMonthName = (value?: number | string | null) => {
  if (typeof value === "string" && monthNames.includes(value)) return value;
  const monthNumber = Number(value);
  return monthNumber >= 1 && monthNumber <= 12
    ? monthNames[monthNumber - 1]
    : "January";
};
const getSchoolFormData = (school: School) => ({
  schoolName: school.name || "",
  shortName: school.short_name || "",
  email: school.email || "",
  phone: school.phone || "",
  address: school.address || "",
  city: school.city || "",
  country: school.country || "Kenya",
  website: school.website || "",
  currency: school.currency || "KES",
  academicYearStart: getMonthName(school.academic_year_start_month),
  academicYearEnd: getMonthName(school.academic_year_end_month),
  termSystem: school.term_system || "terms",
  numberOfTerms: school.number_of_terms ?? 3,
  gradingSystem:
    school.grading_system === "grades"
      ? "letter"
      : school.grading_system || "percentage",
  passingMark: school.passing_mark ?? 50,
  officialRegistrationNumber: school.official_registration_number || "",
  registrationAuthority: school.registration_authority || "",
  registrationDate: school.registration_date?.slice(0, 10) || "",
  bankName: school.bank_name || "",
  branchName: school.branch_name || "",
  bankAccountName: school.bank_account_name || "",
  bankAccountNumber: school.bank_account_number || "",
  paybillNumber: school.paybill_number || "",
  paymentInstructions: school.payment_instructions || "",
  logo: null as File | null,
});

export default function EditSchoolBasicInfoPage() {
  const router = useRouter();
  const { user: currentUser } = useCurrentUser();
  const { currentSchool, refreshSchools, setCurrentSchool } = useCurrentSchool() as {
    currentSchool: School | null;
    refreshSchools: () => Promise<void>;
    setCurrentSchool: (s: School | null) => void;
  };

  const [formData, setFormData] = useState({
    schoolName: "",
    shortName: "",
    email: "",
    phone: "",
    address: "",
    city: "",
    country: "Kenya",
    website: "",
    currency: "KES",
    academicYearStart: "January",
    academicYearEnd: "December",
    termSystem: "terms",
    numberOfTerms: 3,
    gradingSystem: "percentage",
    passingMark: 50,
    officialRegistrationNumber: "",
    registrationAuthority: "",
    registrationDate: "",
    bankName: "",
    branchName: "",
    bankAccountName: "",
    bankAccountNumber: "",
    paybillNumber: "",
    paymentInstructions: "",
    logo: null as File | null,
  });

  const [isSaving, setIsSaving] = useState(false);
  const [isLoadingProfile, setIsLoadingProfile] = useState(false);
  const [profileLoadError, setProfileLoadError] = useState<string | null>(null);
  const [deleteConfirmationOpen, setDeleteConfirmationOpen] = useState(false);
  const [deleteConfirmationName, setDeleteConfirmationName] = useState("");
  const [deleteAcknowledged, setDeleteAcknowledged] = useState(false);
  const [isDeletingSchool, setIsDeletingSchool] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    if (currentSchool) setFormData(getSchoolFormData(currentSchool));
  }, [currentSchool]);

  useEffect(() => {
    setDeleteConfirmationOpen(false);
    setDeleteConfirmationName("");
    setDeleteAcknowledged(false);
    setDeleteError(null);
  }, [currentSchool?.id]);

  useEffect(() => {
    if (!currentSchool?.id) return;
    let cancelled = false;
    setIsLoadingProfile(true);
    setProfileLoadError(null);
    (async () => {
      try {
        const res = await api.get(`/schools/${currentSchool.id}/`);
        if (!cancelled && res.data) setCurrentSchool(res.data as School);
      } catch (error) {
        console.error("Failed to load full school profile:", error);
        if (!cancelled) {
          setProfileLoadError(
            "Some saved profile details could not be loaded. Please reload before saving changes."
          );
        }
      } finally {
        if (!cancelled) setIsLoadingProfile(false);
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentSchool?.id]);

  const updateForm = <K extends keyof typeof formData>(key: K, value: typeof formData[K]) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
  };

  const handleSave = async () => {
    if (!currentSchool?.id) {
      toast.error("No school selected");
      return;
    }

    setIsSaving(true);

    try {
      const payload = new FormData();
      payload.append("name", formData.schoolName.trim());
      payload.append("short_name", formData.shortName.trim());
      payload.append("email", formData.email.trim());
      payload.append("phone", formData.phone.trim());
      payload.append("address", formData.address.trim());
      payload.append("city", formData.city.trim());
      payload.append("country", formData.country.trim());
      payload.append("website", formData.website.trim());
      payload.append("currency", formData.currency.trim());
      payload.append("academic_year_start_month", formData.academicYearStart);
      payload.append("academic_year_end_month", formData.academicYearEnd);
      payload.append("term_system", formData.termSystem);
      payload.append("number_of_terms", formData.numberOfTerms.toString());
      payload.append("grading_system", formData.gradingSystem);
      payload.append("passing_mark", formData.passingMark.toString());
      payload.append("official_registration_number", formData.officialRegistrationNumber.trim());
      payload.append("registration_authority", formData.registrationAuthority.trim());

      payload.append("registration_date", formData.registrationDate);
      payload.append("bank_name", formData.bankName.trim());
      payload.append("branch_name", formData.branchName.trim());
      payload.append("bank_account_name", formData.bankAccountName.trim());
      payload.append("bank_account_number", formData.bankAccountNumber.trim());
      payload.append("paybill_number", formData.paybillNumber.trim());
      payload.append("payment_instructions", formData.paymentInstructions.trim());

      if (formData.logo) {
        payload.append("logo", formData.logo);
      }

      // Do not set Content-Type manually — browser must add multipart boundary
      await api.patch(`/schools/${currentSchool.id}/`, payload);

      // Reload FULL school detail so bank fields persist in context + form prefill
      try {
        const detail = await api.get(`/schools/${currentSchool.id}/`);
        if (detail.data) {
          const savedSchool = detail.data as School;
          setCurrentSchool(savedSchool);
          setFormData(getSchoolFormData(savedSchool));
        }
      } catch {
        await refreshSchools();
      }

      toast.success("School information updated successfully!", {
        style: { background: colors.secondary, color: 'white' }
      });
    } catch (error: unknown) {
      const response = axios.isAxiosError(error) ? error.response : undefined;
      const status = response?.status;
      const data: unknown = response?.data;
      const detail =
        typeof data === "object" &&
        data !== null &&
        "detail" in data &&
        typeof data.detail === "string"
          ? data.detail
          : undefined;
      let msg =
        (typeof data === "string" && data) ||
        detail ||
        (error instanceof Error ? error.message : undefined) ||
        "Failed to update school";
      if (data && typeof data === "object" && !Array.isArray(data) && !detail) {
        const parts = Object.entries(data as Record<string, unknown>)
          .slice(0, 4)
          .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`);
        if (parts.length) msg = parts.join(" · ");
      }
      if (!response) {
        msg =
          "Network/CORS error — the hosted site cannot reach the API. Check NEXT_PUBLIC_API_URL on Netlify and CORS_ALLOWED_ORIGINS on the backend (Deplexo).";
      } else if (status === 403) {
        msg = msg || "Permission denied — you must be a member/owner of this school.";
      } else if (status === 413) {
        msg = "Logo file is too large for the server.";
      } else if (status !== undefined && status >= 500 && formData.logo) {
        msg =
          (typeof msg === "string" ? msg + " " : "") +
          "Server error while saving (often logo/Cloudinary). Set CLOUDINARY_URL on Deplexo or save without a new logo.";
      }
      console.error("School basic-info save failed", status, data || error);
      toast.error(String(msg).slice(0, 280), {

        duration: 6000,
      });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteSchool = async () => {
    if (
      !currentSchool ||
      currentSchool.owner !== currentUser?.id ||
      !currentSchool.can_delete ||
      deleteConfirmationName !== currentSchool.name ||
      !deleteAcknowledged
    ) {
      return;
    }

    setIsDeletingSchool(true);
    setDeleteError(null);
    try {
      await api.delete(`/schools/${currentSchool.id}/`, {
        data: {
          confirmation_name: currentSchool.name,
          acknowledge_cascade: true,
        },
      });
      removeActiveSchool();
      clearSchoolCache();
      setCurrentSchool(null);
      setDeleteConfirmationOpen(false);
      toast.success(`${currentSchool.name} was deleted.`);
      void refreshSchools().catch((refreshError) => {
        console.error("Could not refresh schools after deletion:", refreshError);
      });
      router.replace("/resolve");
    } catch (error: unknown) {
      const response = axios.isAxiosError(error) ? error.response : undefined;
      const data: unknown = response?.data;
      const detail =
        typeof data === "object" &&
        data !== null &&
        "detail" in data &&
        typeof data.detail === "string"
          ? data.detail
          : undefined;
      const message =
        detail ||
        (error instanceof Error ? error.message : "The school could not be deleted.");
      setDeleteError(message);
      toast.error(message);
    } finally {
      setIsDeletingSchool(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-50/50 via-slate-50 to-primary-50/30 p-6 md:p-10">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: "easeOut" }}
        className="max-w-5xl mx-auto"
      >
        {/* Glass Card Container */}
        <div
          className="backdrop-blur-xl bg-white/70 border border-white/30 rounded-3xl shadow-2xl shadow-black/5 overflow-hidden"
          style={{ background: 'rgba(255, 255, 255, 0.65)' }}
        >
          {/* Header */}
          <div className="px-8 py-10 bg-gradient-to-r from-[var(--primary)] to-primary-900 text-white">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-white/20 backdrop-blur-sm rounded-xl">
                <Building2 className="h-8 w-8" />
              </div>
              <div>
                <h1 className="text-3xl font-bold tracking-tight">Edit School Profile</h1>
                <p className="text-primary-100/90 mt-1.5 opacity-90">
                  Keep your school&apos;s information up-to-date and beautiful
                </p>
              </div>
            </div>
          </div>

          {isLoadingProfile && (
            <p className="px-8 pt-6 text-sm text-slate-600" role="status">
              Loading saved school profile...
            </p>
          )}
          {profileLoadError && (
            <p className="mx-8 mt-6 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" role="alert">
              {profileLoadError}
              {" "}
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="font-semibold underline"
              >
                Reload profile
              </button>
            </p>
          )}

          {/* Form Content */}
          <fieldset
            disabled={isLoadingProfile || Boolean(profileLoadError)}
            className="min-w-0 border-0 p-0"
          >
          <div className="space-y-10 p-8 md:p-12">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
              {/* School Name */}
              <div className="space-y-2 group">
                <Label className="text-base font-medium text-slate-700 group-focus-within:text-[var(--primary)] transition-colors">
                  School Full Name
                </Label>
                <div className="relative">
                  <Input
                    value={formData.schoolName}
                    onChange={(e) => updateForm("schoolName", e.target.value)}
                    className="h-12 rounded-xl border-slate-200 focus:border-[var(--accent)] focus:ring-[var(--accent)]/30 transition-all shadow-sm hover:shadow-md"
                    placeholder="e.g. The Destiny Scholars School"
                  />
                </div>
              </div>

              {/* Short Name */}
              <div className="space-y-2 group">
                <Label className="text-base font-medium text-slate-700 group-focus-within:text-[var(--primary)] transition-colors">
                  Short Name
                </Label>
                <Input
                  value={formData.shortName}
                  onChange={(e) => updateForm("shortName", e.target.value)}
                  className="h-12 rounded-xl border-slate-200 focus:border-[var(--accent)] focus:ring-[var(--accent)]/30 transition-all shadow-sm hover:shadow-md"
                  placeholder="e.g. TDSS"
                />
              </div>

              {/* Email & Phone */}
              <div className="space-y-2 group">
                <Label className="text-base font-medium text-slate-700 group-focus-within:text-[var(--primary)] transition-colors">
                  Official Email
                </Label>
                <div className="relative">
                  <Mail className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-slate-400 group-focus-within:text-[var(--accent)] transition-colors" />
                  <Input
                    type="email"
                    className="h-12 pl-12 rounded-xl border-slate-200 focus:border-[var(--accent)] focus:ring-[var(--accent)]/30 transition-all shadow-sm hover:shadow-md"
                    value={formData.email}
                    onChange={(e) => updateForm("email", e.target.value)}
                    placeholder="admin@school.ac.ke"
                  />
                </div>
              </div>

              <div className="space-y-2 group">
                <Label className="text-base font-medium text-slate-700 group-focus-within:text-[var(--primary)] transition-colors">
                  Phone Number
                </Label>
                <div className="relative">
                  <Phone className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-slate-400 group-focus-within:text-[var(--accent)] transition-colors" />
                  <Input
                    type="tel"
                    className="h-12 pl-12 rounded-xl border-slate-200 focus:border-[var(--accent)] focus:ring-[var(--accent)]/30 transition-all shadow-sm hover:shadow-md"
                    value={formData.phone}
                    onChange={(e) => updateForm("phone", e.target.value)}
                    placeholder="+254 700 123 456"
                  />
                </div>
              </div>

              {/* Address */}
              <div className="lg:col-span-2 space-y-2 group">
                <Label className="text-base font-medium text-slate-700 group-focus-within:text-[var(--primary)] transition-colors">
                  Physical Address
                </Label>
                <div className="relative">
                  <MapPin className="absolute left-4 top-4 h-5 w-5 text-slate-400 group-focus-within:text-[var(--accent)] transition-colors" />
                  <Input
                    className="h-12 pl-12 rounded-xl border-slate-200 focus:border-[var(--accent)] focus:ring-[var(--accent)]/30 transition-all shadow-sm hover:shadow-md"
                    value={formData.address}
                    onChange={(e) => updateForm("address", e.target.value)}
                    placeholder="Malindi Complex, Along Malindi - Lamu Road, Malindi"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <Label>City / Town</Label>
                <Input
                  value={formData.city}
                  onChange={(e) => updateForm("city", e.target.value)}
                  placeholder="e.g. Nairobi"
                  className="h-11 rounded-xl"
                />
              </div>

              <div className="space-y-2">
                <Label>Country</Label>
                <Input
                  value={formData.country}
                  onChange={(e) => updateForm("country", e.target.value)}
                  placeholder="e.g. Kenya"
                  className="h-11 rounded-xl"
                />
              </div>

              <div className="space-y-2">
                <Label>Website</Label>
                <Input
                  type="url"
                  value={formData.website}
                  onChange={(e) => updateForm("website", e.target.value)}
                  placeholder="https://school.example"
                  className="h-11 rounded-xl"
                />
              </div>

              <div className="space-y-2">
                <Label>Currency</Label>
                <select
                  value={formData.currency}
                  onChange={(e) => updateForm("currency", e.target.value)}
                  className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                >
                  {[
                    ["KES", "Kenyan Shilling"],
                    ["USD", "US Dollar"],
                    ["EUR", "Euro"],
                    ["GBP", "British Pound"],
                    ["UGX", "Ugandan Shilling"],
                    ["TZS", "Tanzanian Shilling"],
                    ["RWF", "Rwandan Franc"],
                    ["NGN", "Nigerian Naira"],
                  ].map(([code, label]) => (
                    <option key={code} value={code}>
                      {code} — {label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="lg:col-span-2 space-y-2 border-t border-slate-200 pt-6">
                <h3 className="text-xl font-semibold text-slate-800">
                  Academic & Registration Details
                </h3>
                <div className="mt-4 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
                  <div className="space-y-2">
                    <Label>Academic Year Starts</Label>
                    <select
                      value={formData.academicYearStart}
                      onChange={(e) => updateForm("academicYearStart", e.target.value)}
                      className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                    >
                      {monthNames.map((month) => (
                        <option key={month} value={month}>{month}</option>
                      ))}
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label>Academic Year Ends</Label>
                    <select
                      value={formData.academicYearEnd}
                      onChange={(e) => updateForm("academicYearEnd", e.target.value)}
                      className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                    >
                      {monthNames.map((month) => (
                        <option key={month} value={month}>{month}</option>
                      ))}
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label>Term System</Label>
                    <select
                      value={formData.termSystem}
                      onChange={(e) => updateForm("termSystem", e.target.value)}
                      className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                    >
                      <option value="terms">Terms</option>
                      <option value="semesters">Semesters</option>
                      <option value="quarters">Quarters</option>
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label>Number of Terms</Label>
                    <Input
                      type="number"
                      min={1}
                      max={6}
                      value={formData.numberOfTerms}
                      onChange={(e) => updateForm("numberOfTerms", Number(e.target.value))}
                      className="h-11 rounded-xl"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Grading System</Label>
                    <select
                      value={formData.gradingSystem}
                      onChange={(e) => updateForm("gradingSystem", e.target.value)}
                      className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                    >
                      <option value="cbc">Kenya CBC / KJSEA</option>
                      <option value="kenya_844">Kenya 8-4-4</option>
                      <option value="percentage">Percentage</option>
                      <option value="points">Points</option>
                      <option value="letter">Letter Grades</option>
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label>Passing Mark (%)</Label>
                    <Input
                      type="number"
                      min={0}
                      max={100}
                      value={formData.passingMark}
                      onChange={(e) => updateForm("passingMark", Number(e.target.value))}
                      className="h-11 rounded-xl"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Official Registration Number</Label>
                    <Input
                      value={formData.officialRegistrationNumber}
                      onChange={(e) => updateForm("officialRegistrationNumber", e.target.value)}
                      className="h-11 rounded-xl"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Registration Authority</Label>
                    <Input
                      value={formData.registrationAuthority}
                      onChange={(e) => updateForm("registrationAuthority", e.target.value)}
                      className="h-11 rounded-xl"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Registration Date</Label>
                    <Input
                      type="date"
                      value={formData.registrationDate}
                      onChange={(e) => updateForm("registrationDate", e.target.value)}
                      className="h-11 rounded-xl"
                    />
                  </div>
                </div>
                <div className="mt-6 flex justify-end border-t border-slate-200 pt-5">
                  <Button
                    type="button"
                    onClick={handleSave}
                    disabled={isSaving || isLoadingProfile || Boolean(profileLoadError)}
                    size="lg"
                    className="min-w-[200px] bg-primary text-primary-foreground hover:bg-primary/90 shadow-lg transition-all duration-300"
                  >
                    {isSaving ? (
                      <>
                        <RefreshCw className="mr-2 h-5 w-5 animate-spin" />
                        Saving...
                      </>
                    ) : (
                      <>
                        <Save className="mr-2 h-5 w-5" />
                        Save Changes
                      </>
                    )}
                  </Button>
                </div>
              </div>

              {/* Logo Section */}
              <div className="lg:col-span-2 space-y-3">
                <Label className="text-base font-medium text-slate-700">School Logo</Label>
                <div className="flex flex-col md:flex-row gap-6 items-start">
                  <label className="flex-1 cursor-pointer group">
                    <div className="border-2 border-dashed border-slate-300 rounded-2xl p-8 text-center hover:border-[var(--accent)] hover:bg-[var(--accent)]/5 transition-all duration-300">
                      <Upload className="mx-auto h-12 w-12 text-slate-400 group-hover:text-[var(--accent)] transition-colors" />
                      <p className="mt-4 text-slate-600 group-hover:text-[var(--accent)] transition-colors">
                        Click to upload new logo
                      </p>
                      <p className="text-xs text-slate-400 mt-1">PNG, JPG • max 5MB</p>
                      {formData.logo && (
                        <p className="mt-3 text-[var(--accent)] font-medium">
                          Selected: {formData.logo.name}
                        </p>
                      )}
                    </div>
                    <input
                      type="file"
                      className="hidden"
                      accept="image/*"
                      onChange={(e: ChangeEvent<HTMLInputElement>) => {
                        const file = e.target.files?.[0];
                        if (file) updateForm("logo", file);
                      }}
                    />
                  </label>

                  {/* Current Logo Preview */}
                  {currentSchool?.logo && !formData.logo && (
                    <motion.div
                      initial={{ opacity: 0, scale: 0.95 }}
                      animate={{ opacity: 1, scale: 1 }}
                      className="w-32 h-32 rounded-2xl overflow-hidden border-2 border-white shadow-lg"
                    >
                      <img
                        src={resolveMediaUrl(currentSchool.logo) || undefined}
                        alt="Current school logo"
                        className="w-full h-full object-cover"
                      />
                    </motion.div>
                  )}
                </div>
              </div>
              {/* Financial & Banking Section */}
              <div className="lg:col-span-2 pt-6 border-t border-slate-200">
                <h3 className="text-xl font-semibold text-slate-800 mb-6 flex items-center gap-2">
                  <Building2 className="h-5 w-5 text-[var(--primary)]" />
                  Financial & Banking Details
                </h3>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {/* Bank Name */}
                  <div className="space-y-2">
                    <Label>Bank Name</Label>
                    <Input
                      value={formData.bankName}
                      onChange={(e) => updateForm("bankName", e.target.value)}
                      placeholder="e.g. KCB Bank"
                      className="h-11 rounded-xl"
                    />
                  </div>

                  {/* Account Name */}
                  <div className="space-y-2">
                    <Label>Bank Account Name</Label>
                    <Input
                      value={formData.bankAccountName}
                      onChange={(e) => updateForm("bankAccountName", e.target.value)}
                      placeholder="e.g. Destiny Scholars School"
                      className="h-11 rounded-xl"
                    />
                  </div>

                  {/* Account Number */}
                  <div className="space-y-2">
                    <Label>Account Number</Label>
                    <Input
                      value={formData.bankAccountNumber}
                      onChange={(e) => updateForm("bankAccountNumber", e.target.value)}
                      placeholder="011XXXXXXXXXX"
                      className="h-11 rounded-xl"
                    />
                  </div>

                  {/* Branch */}
                  <div className="space-y-2">
                    <Label>Branch Name</Label>
                    <Input
                      value={formData.branchName}
                      onChange={(e) => updateForm("branchName", e.target.value)}
                      placeholder="e.g. Westlands"
                      className="h-11 rounded-xl"
                    />
                  </div>

                  {/* M-Pesa Paybill */}
                  <div className="space-y-2">
                    <Label>M-Pesa Paybill / Till</Label>
                    <Input
                      value={formData.paybillNumber}
                      onChange={(e) => updateForm("paybillNumber", e.target.value)}
                      placeholder="e.g. 400222"
                      className="h-11 rounded-xl"
                    />
                  </div>

                  {/* Payment Instructions */}
                  <div className="md:col-span-2 lg:col-span-3 space-y-2">
                    <Label>Payment Instructions (for PDF)</Label>
                    <Input
                      value={formData.paymentInstructions}
                      onChange={(e) => updateForm("paymentInstructions", e.target.value)}
                      placeholder="e.g. Please use student name and application ID as reference."
                      className="h-11 rounded-xl"
                    />
                  </div>
                </div>
              </div>
            </div>


            {/* Save Button */}
            <div className="flex justify-end pt-8">
              <Button
                onClick={handleSave}
                disabled={isSaving || isLoadingProfile || Boolean(profileLoadError)}
                size="lg"
                className="min-w-[200px] bg-primary text-primary-foreground hover:bg-primary/90 shadow-lg transition-all duration-300"
              >
                {isSaving ? (
                  <>
                    <RefreshCw className="mr-2 h-5 w-5 animate-spin" />
                    Saving...
                  </>
                ) : (
                  <>
                    <Save className="mr-2 h-5 w-5" />
                    Save Changes
                  </>
                )}
              </Button>
            </div>
          </div>
          </fieldset>

          {currentSchool && currentSchool.owner === currentUser?.id && (
            <section className="border-t border-red-200 bg-red-50/70 px-8 py-8 md:px-12" aria-labelledby="delete-school-title">
              <div className="flex flex-col gap-5 md:flex-row md:items-start md:justify-between">
                <div>
                  <h2 id="delete-school-title" className="text-lg font-bold text-red-950">
                    Danger zone
                  </h2>
                  <p className="mt-1 max-w-2xl text-sm text-red-900">
                    Permanently deletes this school and its linked records, even if setup is marked complete. Type the exact school name to confirm.
                  </p>
                  {!currentSchool.can_delete && (
                    <p className="mt-2 text-sm font-medium text-red-900">
                      Deletion is currently disabled. A platform administrator must temporarily enable it on the backend, then reload this page.
                    </p>
                  )}
                </div>
                {currentSchool.can_delete && !deleteConfirmationOpen && (
                  <button
                    type="button"
                    onClick={() => {
                      setDeleteError(null);
                      setDeleteConfirmationOpen(true);
                    }}
                    className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-red-700 bg-white px-4 py-2.5 text-sm font-semibold text-red-800 hover:bg-red-100"
                  >
                    <Trash2 className="h-4 w-4" />
                    Delete school and linked data
                  </button>
                )}
              </div>

              {deleteConfirmationOpen && currentSchool.can_delete && (
                <div className="mt-6 max-w-2xl space-y-4 rounded-xl border border-red-300 bg-white p-5">
                  <p className="font-semibold text-red-950">
                    This cannot be undone, including for a completed school. Enter <strong>{currentSchool.name}</strong> to confirm.
                  </p>
                  <input
                    type="text"
                    value={deleteConfirmationName}
                    onChange={(event) => setDeleteConfirmationName(event.target.value)}
                    aria-label="Type the exact school name to confirm deletion"
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
                    autoComplete="off"
                  />
                  <label className="flex items-start gap-3 text-sm text-gray-800">
                    <input
                      type="checkbox"
                      checked={deleteAcknowledged}
                      onChange={(event) => setDeleteAcknowledged(event.target.checked)}
                      className="mt-1 h-4 w-4 accent-red-700"
                    />
                    <span>I understand this permanently deletes the school and its linked data, and no backup has been confirmed.</span>
                  </label>
                  {deleteError && (
                    <p role="alert" className="text-sm font-medium text-red-800">
                      {deleteError}
                    </p>
                  )}
                  <div className="flex flex-wrap justify-end gap-3">
                    <button
                      type="button"
                      disabled={isDeletingSchool}
                      onClick={() => {
                        setDeleteConfirmationOpen(false);
                        setDeleteConfirmationName("");
                        setDeleteAcknowledged(false);
                        setDeleteError(null);
                      }}
                      className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-800 hover:bg-gray-50 disabled:opacity-60"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      disabled={
                        isDeletingSchool ||
                        deleteConfirmationName !== currentSchool.name ||
                        !deleteAcknowledged
                      }
                      onClick={handleDeleteSchool}
                      className="inline-flex items-center gap-2 rounded-lg bg-red-700 px-4 py-2 text-sm font-semibold text-white hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Trash2 className="h-4 w-4" />
                      {isDeletingSchool ? "Deleting..." : "Permanently delete school"}
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}
        </div>
      </motion.div>
    </div>
  );
}