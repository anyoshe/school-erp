"use client";

import { Suspense, useState, useEffect, ChangeEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import axios from "axios";
import api from "@/utils/api";
import publicApi from "@/utils/publicApi";
import {
  Building2,
  Calendar,
  GraduationCap,
  DollarSign,
  CheckCircle,
  ChevronLeft,
  ChevronRight,
  Upload,
  Globe,
  MapPin,
  Phone,
  Mail,
  Loader2,
  Users,
} from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { setActiveSchool } from "@/utils/auth";

interface CurriculumTemplate {
  id: number;
  name: string;
  short_code: string;
  description: string;
}

interface GradeLevelTemplate {
  id: number;
  name: string;
  short_name: string;
  order: number;
}

interface DepartmentTemplate {
  id: number;
  name: string;
  short_name: string;
  code: string;
}

interface FormData {
  schoolName: string;
  shortName: string;
  logo: File | null;
  address: string;
  city: string;
  country: string;
  officialRegistrationNumber: string;
  registrationAuthority: string;
  registrationDate: string;
  phone: string;
  email: string;
  website: string;
  currency: string;
  academicYearStart: string;
  academicYearEnd: string;
  termSystem: "terms" | "semesters";
  numberOfTerms: number;
  gradingSystem: "percentage" | "points" | "grades";
  passingMark: number;


  selectedCurriculumId?: number;
  selectedGradeLevelIds: number[];
  selectedDepartmentIds: number[];

  // === Better Structure (Recommended) ===
  pathways: { name: string; id?: number }[];           // Will get real IDs after creation

  tracks: Record<string, string[]>;                    // pathwayName → track names

  // Per Grade Level (most accurate)
  sections: Record<number, string[]>;                  // gradeLevelId → sections
  streams: Record<number, string[]>;                   // gradeLevelId → streams


  bankName: string;
  branchName: string;
  bankAccountName: string;
  bankAccountNumber: string;
  paybillNumber: string;
  paymentInstructions: string;
}

const steps = [
  { id: 1, name: "School Info", icon: Building2 },
  { id: 2, name: "Academic Structure", icon: Calendar },
  { id: 3, name: "Curriculum Setup", icon: GraduationCap },
  { id: 4, name: "Departments & Grades", icon: GraduationCap },
  { id: 5, name: "Student Classification", icon: Users },        // ← NEW STEP
  { id: 6, name: "Payment Details", icon: DollarSign },
  { id: 7, name: "Complete", icon: CheckCircle },
] as const;

function asApiList(data: unknown): any[] {
  if (Array.isArray(data)) return data;
  if (data && typeof data === "object") {
    const d = data as any;
    if (Array.isArray(d.results)) return d.results;
    if (Array.isArray(d.data)) return d.data;
  }
  return [];
}

function getApiErrorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) {
    return error instanceof Error ? error.message : "An unexpected error occurred.";
  }

  const responseData: unknown = error.response?.data;
  if (typeof responseData === "string" && responseData.trim()) {
    return responseData.slice(0, 1200);
  }

  if (responseData && typeof responseData === "object") {
    const data = responseData as Record<string, unknown>;
    const formatValue = (value: unknown) => {
      if (typeof value === "string") return value;
      if (Array.isArray(value)) return value.map(String).join(", ");
      return JSON.stringify(value);
    };
    for (const key of ["detail", "error", "message"]) {
      if (data[key] !== undefined && data[key] !== null) {
        return `${formatValue(data[key])}`.slice(0, 1200);
      }
    }
    const validationErrors = Object.entries(data)
      .map(([field, value]) => `${field}: ${formatValue(value)}`)
      .join("; ");
    if (validationErrors) return validationErrors.slice(0, 1200);
  }

  if (error.response) return `The API returned HTTP ${error.response.status}.`;
  return `Could not connect to the API: ${error.message}`;
}

function SetupWizardContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const isNewSchoolMode = searchParams.get("mode") === "new";

  const [currentStep, setCurrentStep] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [schoolId, setSchoolId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [schoolNameError, setSchoolNameError] = useState(false);

  // Dynamic data from backend
  const [curriculumTemplates, setCurriculumTemplates] = useState<CurriculumTemplate[]>([]);
  const [curriculumLoadError, setCurriculumLoadError] = useState<string | null>(null);
  const [gradeLevels, setGradeLevels] = useState<GradeLevelTemplate[]>([]);
  const [departments, setDepartments] = useState<DepartmentTemplate[]>([]);
  const [structureLoadError, setStructureLoadError] = useState<string | null>(null);
  const [structureRetryCount, setStructureRetryCount] = useState(0);

  const [formData, setFormData] = useState<FormData>({
    schoolName: "",
    shortName: "",
    logo: null,
    address: "",
    city: "",
    country: "Kenya",
    officialRegistrationNumber: "",
    registrationAuthority: "",
    registrationDate: "",
    phone: "",
    email: "",
    website: "",
    currency: "KES",
    academicYearStart: "January",
    academicYearEnd: "December",
    termSystem: "terms",
    numberOfTerms: 3,
    gradingSystem: "percentage",
    passingMark: 50,
    selectedCurriculumId: undefined,
    selectedGradeLevelIds: [],
    selectedDepartmentIds: [],
    // In useState initial formData
    pathways: [{ name: "STEM" }, { name: "Humanities" }, { name: "Arts & Sports" }],
    tracks: {
      "STEM": ["Pure Sciences", "Technical"],
      "Humanities": ["Social Sciences", "Languages"],
      "Arts & Sports": ["Performing Arts"],
    },
    sections: {},
    streams: {},

    bankName: "",
    branchName: "",
    bankAccountName: "",
    bankAccountNumber: "",
    paybillNumber: "",
    paymentInstructions: "Please include the student name and application ID as the payment reference.",
  });

  // Fetch curriculum templates on mount
  useEffect(() => {
    const fetchTemplates = async () => {
      try {
        const res = await publicApi.get("/academics/curriculum-templates/");
        setCurriculumTemplates(asApiList(res.data));
        setCurriculumLoadError(null);
      } catch (loadError) {
        const message = getApiErrorMessage(loadError);
        setCurriculumLoadError(message);
        console.error("Failed to load curriculum templates:", loadError);
        toast.error("Could not load curriculum options", { description: message });
      }
    };
    fetchTemplates();

    // Load existing school data if editing
    if (!isNewSchoolMode) {
      const loadExisting = async () => {
        try {
          const res = await api.get("/schools/active/");
          setSchoolId(res.data.id);
          setFormData((prev) => ({
            ...prev,
            schoolName: res.data.name || prev.schoolName,
            shortName: res.data.short_name || prev.shortName,
            address: res.data.address || prev.address,
            city: res.data.city || prev.city,
            country: res.data.country || prev.country,
            phone: res.data.phone || prev.phone,
            email: res.data.email || prev.email,
            currency: res.data.currency || prev.currency,
          }));
        } catch (err) {
        }
      };
      loadExisting();
    }
  }, [isNewSchoolMode]);

  // When user selects curriculum → fetch its grade levels & all global departments
  useEffect(() => {
    if (!formData.selectedCurriculumId) return;

    const controller = new AbortController();
    const fetchStructure = async () => {
      setStructureLoadError(null);
      setGradeLevels([]);
      setDepartments([]);
      setFormData((prev) => ({
        ...prev,
        selectedGradeLevelIds: [],
        selectedDepartmentIds: [],
      }));
      try {
        setIsLoading(true);

        const res = await publicApi.get("/academics/public/setup-templates/", {
          params: { curriculum: formData.selectedCurriculumId },
          signal: controller.signal,
        });
        const fetchedGrades = asApiList(res.data?.grade_levels);
        setGradeLevels(fetchedGrades);
        if (fetchedGrades.length === 0) {
          setStructureLoadError("No grade levels are available for this curriculum. Retry loading the curriculum data.");
        }
        setFormData((prev) => ({
          ...prev,
          selectedGradeLevelIds: fetchedGrades.map((g: any) => g.id),
        }));

        const fetchedDepts = asApiList(res.data?.departments);
        setDepartments(fetchedDepts);
        setFormData((prev) => ({
          ...prev,
          selectedDepartmentIds: fetchedDepts.map((d: any) => d.id),
        }));
      } catch (err) {
        if (!controller.signal.aborted) {
          setStructureLoadError("Could not load grade levels and departments. Please retry.");
          toast.error("Failed to load grade levels or departments");
          console.error(err);
        }
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    };
    fetchStructure();
    return () => controller.abort();
  }, [formData.selectedCurriculumId, structureRetryCount]);

  const updateForm = <K extends keyof FormData>(key: K, value: FormData[K]) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
    setError(null);
  };

  const validateSchoolName = () => {
    const isValid = Boolean(formData.schoolName.trim());
    setSchoolNameError(!isValid);
    if (!isValid) toast.error("School full name is required.");
    return isValid;
  };

  const toggleGradeLevel = (id: number) => {
    setError(null);
    setFormData((prev) => ({
      ...prev,
      selectedGradeLevelIds: prev.selectedGradeLevelIds.includes(id)
        ? prev.selectedGradeLevelIds.filter((g) => g !== id)
        : [...prev.selectedGradeLevelIds, id],
    }));
  };

  const toggleDepartment = (id: number) => {
    setError(null);
    setFormData((prev) => ({
      ...prev,
      selectedDepartmentIds: prev.selectedDepartmentIds.includes(id)
        ? prev.selectedDepartmentIds.filter((d) => d !== id)
        : [...prev.selectedDepartmentIds, id],
    }));
  };

  const nextStep = () => {
    if (currentStep === 0 && !validateSchoolName()) return;

    if (currentStep === 2 && curriculumLoadError) {
      toast.error("Curriculum options could not be loaded. Retry before continuing.");
      return;
    }

    if (currentStep === 2 && !formData.selectedCurriculumId) {
      if (curriculumTemplates.length > 0) {
        toast.error("Please select a curriculum or continue without one.");
        return;
      }
      toast.message("Continuing without a curriculum template", {
        description: "You can add grades later under Academics.",
      });
    }

    if (currentStep === 3 && formData.selectedCurriculumId) {
      if (structureLoadError || gradeLevels.length === 0) {
        toast.error("Curriculum grade levels are not ready. Retry loading them before continuing.");
        return;
      }
      if (formData.selectedGradeLevelIds.length === 0) {
        toast.error("Select at least one grade level for the selected curriculum.");
        return;
      }
    }

    if (currentStep < steps.length - 1) {
      setCurrentStep((prev) => prev + 1);
    }
  };

  const prevStep = () => {
    setError(null);
    if (currentStep > 0) setCurrentStep((prev) => prev - 1);
  };

  const retryCurriculumTemplates = async () => {
    setIsLoading(true);
    setCurriculumLoadError(null);
    try {
      await publicApi.post("/academics/curriculum-templates/ensure-seed/");
      const res = await publicApi.get("/academics/curriculum-templates/");
      const templates = asApiList(res.data);
      setCurriculumTemplates(templates);
      if (templates.length === 0) {
        const message = "The API returned no curriculum templates after seeding.";
        setCurriculumLoadError(message);
        toast.error(message);
        return;
      }
      toast.success(`${templates.length} curriculum option(s) loaded`);
    } catch (loadError) {
      const message = getApiErrorMessage(loadError);
      setCurriculumLoadError(message);
      toast.error("Could not reload curriculum options", { description: message });
    } finally {
      setIsLoading(false);
    }
  };

  // ─────────────────────────────────────────────────────────────
  // Robust Get-or-Create Helper
  // ─────────────────────────────────────────────────────────────
  const getOrCreateResource = async (
    endpoint: string,
    searchParams: Record<string, any>,
    payload: Record<string, any>
  ): Promise<string> => {
    console.group(`[RESOURCE ${endpoint}]`);
    // Step 1: Try to find existing
    try {
      const searchRes = await api.get(endpoint, { params: searchParams });
      const count = searchRes.data.results?.length || searchRes.data.length || 0;
      if (count > 0) {
        const foundId = searchRes.data.results?.[0]?.id || searchRes.data[0]?.id;
        console.groupEnd();
        return foundId;
      }
    } catch (searchErr: any) {
      console.warn("Search failed:", searchErr?.response?.status, searchErr?.response?.data);
    }

    // Step 2: Create new
    try {
      const createRes = await api.post(endpoint, payload);
      const newId = createRes.data.id;
      console.groupEnd();
      return newId;
    } catch (createErr: any) {
      console.error("Create failed:", createErr?.response?.data);

      // Handle duplicate gracefully
      if (createErr?.response?.status === 400) {
        const detail = createErr?.response?.data?.non_field_errors?.[0] || "";
        if (detail.includes("unique") || detail.includes("duplicate")) {
          console.warn("Duplicate - retrying search...");
          const retryRes = await api.get(endpoint, { params: searchParams });
          const retryId = retryRes.data.results?.[0]?.id || retryRes.data[0]?.id;
          if (retryId) {
            console.groupEnd();
            return retryId;
          }
        }
      }

      console.groupEnd();
      throw createErr;
    }
  };

  const handleComplete = async () => {
    if (!validateSchoolName()) {
      setCurrentStep(0);
      return;
    }

    if (
      formData.selectedCurriculumId &&
      (structureLoadError || gradeLevels.length === 0 || formData.selectedGradeLevelIds.length === 0)
    ) {
      setCurrentStep(3);
      toast.error(
        structureLoadError ||
          "Select at least one grade level before finalizing the selected curriculum."
      );
      return;
    }

    setIsLoading(true);
    setError(null);

    console.group("=== SETUP WIZARD COMPLETE FLOW ===");
    let failedStage = "saving school details";
    try {
      let currentSchoolId: string;


      // ── SCHOOL CREATION / UPDATE ───────────────────────────────────
      const schoolForm = new FormData();

      // Basic Info
      schoolForm.append("name", formData.schoolName.trim());
      schoolForm.append("short_name", formData.shortName || "");
      schoolForm.append("email", formData.email || "");
      schoolForm.append("phone", formData.phone || "");
      schoolForm.append("address", formData.address || "");
      schoolForm.append("city", formData.city || "");
      schoolForm.append("country", formData.country || "Kenya");
      schoolForm.append("website", formData.website || "");
      schoolForm.append("currency", formData.currency || "KES");

      // Registration Details
      schoolForm.append("official_registration_number", formData.officialRegistrationNumber || "");
      schoolForm.append("registration_authority", formData.registrationAuthority || "");
      schoolForm.append("registration_date", formData.registrationDate || "");

      // Academic Settings - CONVERT month names to numbers
      const monthToNumber = (monthName: string): string => {
        const months = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"];
        const index = months.indexOf(monthName);
        return index !== -1 ? String(index + 1) : "1";
      };

      schoolForm.append("academic_year_start_month", monthToNumber(formData.academicYearStart));
      schoolForm.append("academic_year_end_month", monthToNumber(formData.academicYearEnd));
      schoolForm.append("term_system", formData.termSystem || "terms");
      schoolForm.append("number_of_terms", String(formData.numberOfTerms || 3));
      schoolForm.append("grading_system", formData.gradingSystem || "percentage");
      schoolForm.append("passing_mark", String(formData.passingMark || 50));

      schoolForm.append("bank_name", formData.bankName.trim());
      schoolForm.append("branch_name", formData.branchName.trim());
      schoolForm.append("bank_account_name", formData.bankAccountName.trim());
      schoolForm.append("bank_account_number", formData.bankAccountNumber.trim());
      schoolForm.append("paybill_number", formData.paybillNumber.trim());
      schoolForm.append("payment_instructions", formData.paymentInstructions.trim());

      // Logo
      if (formData.logo) {
        schoolForm.append("logo", formData.logo);
      }

      if (!schoolId) {
        const newSchoolRes = await api.post("/schools/", schoolForm);
        currentSchoolId = newSchoolRes.data.id;
        if (!currentSchoolId) {
          throw new Error("The school API did not return the created school's ID.");
        }
        setSchoolId(currentSchoolId);
      } else {
        currentSchoolId = schoolId;
        await api.patch(`/schools/${currentSchoolId}/`, schoolForm);
      }

      setActiveSchool(currentSchoolId);
      if (formData.selectedCurriculumId) {
        failedStage = "copying the selected curriculum";
        const copyResponse = await api.post<{
          success: boolean;
          curriculum_id: number;
        }>(
          "/academics/copy-template/",
          {
            template_id: formData.selectedCurriculumId,
            grade_level_ids: formData.selectedGradeLevelIds,
            department_ids: formData.selectedDepartmentIds,
          },
          {
            headers: { "X-School-ID": currentSchoolId },
          }
        );
        if (!copyResponse.data.success || !copyResponse.data.curriculum_id) {
          throw new Error("The curriculum API did not confirm that the selected curriculum was copied.");
        }
      }

      failedStage = "marking setup complete";
      await api.patch(`/schools/${currentSchoolId}/`, { setup_complete: true });
      router.push("/onboarding/select-modules");
      toast.success("School setup completed successfully!");
    } catch (setupError: unknown) {
      console.error("Setup failed:", setupError);
      const msg = `${failedStage}: ${getApiErrorMessage(setupError)}`;
      setError(msg);
      toast.error(msg);
    } finally {
      setIsLoading(false);
      console.groupEnd();
    }
  };

  const progress = ((currentStep + 1) / steps.length) * 100;

  return (
    <div className="min-h-screen bg-gradient-to-br from-teal-50 via-white to-teal-50">
      <div className="max-w-5xl mx-auto px-4 py-8 sm:py-12">
        {/* Progress Bar */}
        <div className="mb-12">
          <div className="flex items-center justify-between mb-6">
            {steps.map((step, index) => (
              <div key={step.id} className="flex items-center">
                <div
                  className={`w-12 h-12 rounded-full flex items-center justify-center transition-all ${index <= currentStep ? "bg-teal-700 text-white shadow-lg" : "bg-gray-200 text-gray-500"
                    }`}
                >
                  <step.icon className="w-6 h-6" />
                </div>
                {index < steps.length - 1 && (
                  <div
                    className={`w-full h-1 mx-2 transition-all ${index < currentStep ? "bg-teal-700" : "bg-gray-300"
                      }`}
                    style={{ width: "80px" }}
                  />
                )}
              </div>
            ))}
          </div>

          <div className="text-center">
            <h2 className="text-2xl font-bold text-gray-900">{steps[currentStep].name}</h2>
            <p className="text-gray-600 mt-2">
              Step {currentStep + 1} of {steps.length}
            </p>
          </div>

          <div className="mt-4 bg-gray-200 rounded-full h-3 overflow-hidden">
            <motion.div
              className="h-full bg-gradient-to-r from-teal-700 to-teal-800"
              initial={{ width: 0 }}
              animate={{ width: `${progress}%` }}
              transition={{ duration: 0.5 }}
            />
          </div>
        </div>

        {/* Step Content */}
        <AnimatePresence mode="wait">
          <motion.div
            key={currentStep}
            initial={{ opacity: 0, x: 50 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -50 }}
            transition={{ duration: 0.3 }}
            className="bg-white rounded-2xl shadow-xl p-6 sm:p-10"
          >
            {/* Step 1: School Information */}
            {currentStep === 0 && (
              <div className="space-y-6">
                <div className="text-center mb-8">
                  <h3 className="text-xl font-semibold text-gray-900">Tell us about your school</h3>
                  <p className="mt-2 text-sm text-gray-600">
                    <span className="font-semibold text-red-600" aria-hidden="true">*</span> Required
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label htmlFor="school-name" className="block text-sm font-medium text-gray-700 mb-2">
                      School Full Name <span className="text-red-600" aria-hidden="true">*</span>
                    </label>
                    <input
                      id="school-name"
                      type="text"
                      value={formData.schoolName}
                      onChange={(e) => {
                        updateForm("schoolName", e.target.value);
                        if (e.target.value.trim()) setSchoolNameError(false);
                      }}
                      placeholder="e.g. St. Mary's Secondary School"
                      maxLength={255}
                      aria-required="true"
                      aria-invalid={schoolNameError}
                      aria-describedby={schoolNameError ? "school-name-error" : undefined}
                      className={`w-full px-4 py-3 border rounded-xl focus:ring-2 focus:ring-primary focus:border-transparent ${
                        schoolNameError ? "border-red-500" : "border-gray-300"
                      }`}
                      required
                    />
                    {schoolNameError && (
                      <p id="school-name-error" role="alert" className="mt-2 text-sm text-red-600">
                        School full name is required.
                      </p>
                    )}
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Short Name / Acronym</label>
                    <input
                      type="text"
                      value={formData.shortName}
                      onChange={(e) => updateForm("shortName", e.target.value)}
                      placeholder="e.g. SMSS"
                      className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Phone Number</label>
                    <div className="relative">
                      <Phone className="absolute left-3 top-3.5 w-5 h-5 text-gray-400" />
                      <input
                        type="tel"
                        value={formData.phone}
                        onChange={(e) => updateForm("phone", e.target.value)}
                        placeholder="+254 700 000 000"
                        className="w-full pl-12 pr-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">School Email</label>
                    <div className="relative">
                      <Mail className="absolute left-3 top-3.5 w-5 h-5 text-gray-400" />
                      <input
                        type="email"
                        value={formData.email}
                        onChange={(e) => updateForm("email", e.target.value)}
                        placeholder="admin@school.edu"
                        className="w-full pl-12 pr-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                      />
                    </div>
                  </div>

                  <div className="md:col-span-2">
                    <label className="block text-sm font-medium text-gray-700 mb-2">Physical Address</label>
                    <div className="relative">
                      <MapPin className="absolute left-3 top-3.5 w-5 h-5 text-gray-400" />
                      <input
                        type="text"
                        value={formData.address}
                        onChange={(e) => updateForm("address", e.target.value)}
                        placeholder="Malindi Complex, Along Malindi - Lamu Road, Malindi"
                        className="w-full pl-12 pr-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Currency</label>
                    <select
                      value={formData.currency}
                      onChange={(e) => updateForm("currency", e.target.value)}
                      className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                    >
                      <option value="KES">Kenyan Shilling (KES)</option>
                      <option value="USD">US Dollar (USD)</option>
                      <option value="EUR">Euro (EUR)</option>
                      <option value="GBP">British Pound (GBP)</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Academic Year</label>
                    <div className="grid grid-cols-2 gap-3">
                      <select
                        value={formData.academicYearStart}
                        onChange={(e) => updateForm("academicYearStart", e.target.value)}
                        className="px-4 py-3 border border-gray-300 rounded-xl"
                      >
                        <option>January</option>
                        <option>August</option>
                        <option>September</option>
                      </select>
                      <select
                        value={formData.academicYearEnd}
                        onChange={(e) => updateForm("academicYearEnd", e.target.value)}
                        className="px-4 py-3 border border-gray-300 rounded-xl"
                      >
                        <option>December</option>
                        <option>July</option>
                        <option>August</option>
                      </select>
                    </div>
                  </div>

                  <div className="md:col-span-2">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Official Registration / Licence Number (Optional)
                    </label>
                    <input
                      type="text"
                      value={formData.officialRegistrationNumber}
                      onChange={(e) => updateForm("officialRegistrationNumber", e.target.value)}
                      placeholder="e.g. MOE/12345/2023"
                      className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                    />
                  </div>

                  <div className="md:col-span-2">
                    <label className="block text-sm font-medium text-gray-700 mb-2">Issuing Authority (Optional)</label>
                    <input
                      type="text"
                      value={formData.registrationAuthority}
                      onChange={(e) => updateForm("registrationAuthority", e.target.value)}
                      placeholder="e.g. Ministry of Education, KNEC"
                      className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Registration Date (Optional)</label>
                    <input
                      type="date"
                      value={formData.registrationDate}
                      onChange={(e) => updateForm("registrationDate", e.target.value)}
                      className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                    />
                  </div>

                  <div className="mt-8 pt-6 border-t border-gray-200">
                    <label className="block text-sm font-medium text-gray-700 mb-4">School Logo (Optional)</label>
                    <div className="flex items-center justify-center w-full">
                      <label className="flex flex-col items-center justify-center w-full h-48 border-2 border-gray-300 border-dashed rounded-xl cursor-pointer hover:bg-gray-50 transition-colors">
                        <div className="flex flex-col items-center justify-center pt-5 pb-6">
                          <Upload className="w-12 h-12 text-gray-400 mb-4" />
                          <p className="text-sm text-gray-600">Click to upload logo</p>
                          <p className="text-xs text-gray-500 mt-2">PNG, JPG up to 5MB</p>
                          {formData.logo && (
                            <p className="text-xs text-teal-700 mt-2">
                              Selected: {formData.logo.name} ({(formData.logo.size / 1024 / 1024).toFixed(2)} MB)
                            </p>
                          )}
                        </div>
                        <input
                          type="file"
                          className="hidden"
                          accept="image/*"
                          onChange={(e: ChangeEvent<HTMLInputElement>) => {
                            const file = e.target.files?.[0];
                            if (file) {
                              if (!file.type.startsWith("image/")) {
                                toast.error("Please upload an image file (PNG/JPG)");
                                return;
                              }
                              if (file.size > 5 * 1024 * 1024) {
                                toast.error("File size exceeds 5MB");
                                return;
                              }
                              updateForm("logo", file);
                            }
                          }}
                        />
                      </label>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Step 2: Academic Structure */}
            {currentStep === 1 && (
              <div className="space-y-8">
                <div className="text-center mb-8">
                  <h3 className="text-xl font-semibold">Define your academic calendar</h3>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-4">Term System</label>
                  <div className="grid grid-cols-2 gap-4">
                    <button
                      type="button"
                      onClick={() => updateForm("termSystem", "terms")}
                      className={`p-6 rounded-xl border-2 transition-all ${formData.termSystem === "terms" ? "border-teal-700 bg-teal-50" : "border-gray-300 hover:border-gray-400"
                        }`}
                    >
                      <div className="font-semibold text-lg">Terms</div>
                      <p className="text-sm text-gray-600 mt-1">3 terms per year (Common in Kenya)</p>
                    </button>
                    <button
                      type="button"
                      onClick={() => updateForm("termSystem", "semesters")}
                      className={`p-6 rounded-xl border-2 transition-all ${formData.termSystem === "semesters" ? "border-teal-700 bg-teal-50" : "border-gray-300 hover:border-gray-400"
                        }`}
                    >
                      <div className="font-semibold text-lg">Semesters</div>
                      <p className="text-sm text-gray-600 mt-1">2 semesters per year</p>
                    </button>
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-4">Grading System</label>
                  <select
                    value={formData.gradingSystem}
                    onChange={(e) => updateForm("gradingSystem", e.target.value as "percentage" | "points" | "grades")}
                    className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary"
                  >
                    <option value="percentage">Percentage (0–100%)</option>
                    <option value="points">Mean Grade Points (A to E)</option>
                    <option value="grades">Letter Grades (A+, A, B+, etc.)</option>
                  </select>
                  <div className="mt-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">Passing Mark</label>
                    <input
                      type="number"
                      value={formData.passingMark}
                      onChange={(e) => updateForm("passingMark", Number(e.target.value))}
                      className="w-32 px-4 py-3 border border-gray-300 rounded-xl"
                      min="0"
                      max="100"
                    />
                    <span className="ml-3 text-gray-600">%</span>
                  </div>
                </div>
              </div>
            )}

            {/* Step 3: Curriculum Setup */}
            {currentStep === 2 && (
              <div className="space-y-6">
                <div className="text-center mb-8">
                  <h3 className="text-xl font-semibold text-gray-900">Choose Your Curriculum</h3>
                  <p className="text-gray-600 mt-2">
                    Select the academic system your school follows (e.g. CBC, 8-4-4)
                  </p>
                </div>

                {curriculumTemplates.length === 0 ? (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-center space-y-3">
                    <p
                      role={curriculumLoadError ? "alert" : undefined}
                      className="text-sm text-amber-950 font-medium"
                    >
                      {curriculumLoadError
                        ? `Could not load curriculum options: ${curriculumLoadError}`
                        : "No curriculum templates are available yet."}
                    </p>
                    <p className="text-xs text-amber-800">
                      {curriculumLoadError
                        ? "Retry loading the required setup data before continuing."
                        : <>You can still continue setup. Add grade levels later under <strong>Academics</strong>.</>}
                    </p>
                    <div className="flex flex-wrap justify-center gap-3">
                      <button
                        type="button"
                        onClick={retryCurriculumTemplates}
                        disabled={isLoading}
                        className="inline-flex items-center justify-center rounded-lg px-4 py-2 text-sm font-semibold"
                        style={{ backgroundColor: "#0F766E", color: "#fff" }}
                      >
                        {isLoading ? "Loading..." : "Retry loading templates"}
                      </button>
                      {!curriculumLoadError && (
                        <button
                          type="button"
                          onClick={() => {
                            toast.message("Continuing without curriculum template");
                            setCurrentStep((s) => s + 1);
                          }}
                          className="inline-flex items-center justify-center rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-900"
                        >
                          Continue without template
                        </button>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                    {curriculumTemplates.map((template) => {
                      const selected = formData.selectedCurriculumId === template.id;
                      return (
                        <button
                          type="button"
                          key={template.id}
                          onClick={() => updateForm("selectedCurriculumId", template.id)}
                          className={`p-5 border-2 rounded-xl text-left transition-all hover:shadow-md ${
                            selected
                              ? "border-teal-700 bg-teal-50 shadow-md ring-2 ring-teal-600/30"
                              : "border-gray-200 bg-white hover:border-teal-300"
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <h4 className="font-semibold text-gray-900">
                              {template.name || `Curriculum #${template.id}`}
                            </h4>
                            {selected && (
                              <span className="text-xs font-bold uppercase text-teal-800 bg-teal-100 px-2 py-0.5 rounded-full">
                                Selected
                              </span>
                            )}
                          </div>
                          {template.description ? (
                            <p className="text-sm text-gray-600 mt-2 line-clamp-3">
                              {template.description}
                            </p>
                          ) : (
                            <p className="text-sm text-gray-500 mt-2">Tap to select this curriculum</p>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {currentStep === 3 && (
              <div className="space-y-10">
                <div className="text-center mb-8">
                  <h3 className="text-xl font-semibold">School Structure</h3>
                  <p className="text-gray-600 mt-2">Select active grade levels and departments</p>
                </div>

                {isLoading ? (
                  <div className="flex flex-col items-center py-12">
                    <Loader2 className="w-10 h-10 animate-spin text-teal-700 mb-4" />
                    <p>Loading structure...</p>
                  </div>
                ) : !formData.selectedCurriculumId ? (
                  <div className="text-center py-12 bg-gray-50 rounded-xl border">
                    <p>Please select a curriculum first</p>
                    <button onClick={() => setCurrentStep(2)} className="mt-4 px-6 py-2 bg-teal-700 text-white rounded-lg">
                      Back to Curriculum
                    </button>
                  </div>
                ) : (
                  <>
                    {structureLoadError && (
                      <div role="alert" className="flex items-center justify-between gap-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                        <span>{structureLoadError}</span>
                        <button
                          type="button"
                          className="shrink-0 font-semibold underline"
                          onClick={() => setStructureRetryCount((count) => count + 1)}
                        >
                          Retry
                        </button>
                      </div>
                    )}
                    {/* Grade Levels */}
                    <div>
                      <label className="block text-sm font-semibold mb-4">Grade / Form Levels</label>
                      {gradeLevels.length === 0 ? (
                        <p className="text-sm text-gray-500">No grade levels are available for this curriculum.</p>
                      ) : (
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                          {gradeLevels.map((level) => (
                            <label key={level.id} className="flex items-center gap-3 p-4 border rounded-xl hover:bg-gray-50 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={formData.selectedGradeLevelIds.includes(level.id)}
                                onChange={() => toggleGradeLevel(level.id)}
                                className="w-5 h-5 text-teal-700"
                              />
                              <span className="font-medium">{level.name}</span>
                            </label>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* Departments */}
                    <div>
                      <label className="block text-sm font-semibold mb-4">Departments</label>
                      {departments.length === 0 ? (
                        <p className="text-sm text-gray-500">No departments are currently available.</p>
                      ) : (
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                          {departments.map((dept) => (
                            <label key={dept.id} className="flex items-center gap-3 p-4 border rounded-xl hover:bg-gray-50 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={formData.selectedDepartmentIds.includes(dept.id)}
                                onChange={() => toggleDepartment(dept.id)}
                                className="w-5 h-5 text-teal-700"
                              />
                              <span className="font-medium">{dept.name}</span>
                            </label>
                          ))}
                        </div>
                      )}
                    </div>
                  </>
                )}
              </div>
            )}

            {/* Step 5: Student Classification - Enhanced */}
            {currentStep === 4 && (
              <div className="space-y-12">
                <div className="text-center">
                  <h3 className="text-2xl font-semibold">Define Student Classifications</h3>
                  <p className="text-gray-600 mt-2">This will be used for student placement</p>
                </div>

                {/* Pathways + Tracks */}
                <div className="p-6 border rounded-2xl bg-white">
                  <label className="block font-semibold text-lg mb-4">Pathways & Tracks (Senior Secondary)</label>

                  {formData.pathways.map((pathway, pIndex) => (
                    <div key={pIndex} className="mb-8 last:mb-0 p-5 bg-gray-50 rounded-xl">
                      <div className="flex justify-between items-center mb-3">
                        <input
                          type="text"
                          value={pathway.name}
                          onChange={(e) => {
                            const newPathways = [...formData.pathways];
                            newPathways[pIndex].name = e.target.value;
                            updateForm("pathways", newPathways);
                          }}
                          className="font-semibold bg-transparent border-b focus:outline-none"
                        />
                        <button onClick={() => {
                          const newPathways = formData.pathways.filter((_, i) => i !== pIndex);
                          const newTracks = { ...formData.tracks };
                          delete newTracks[pathway.name];
                          updateForm("pathways", newPathways);
                          updateForm("tracks", newTracks);
                        }} className="text-red-500 text-xl">×</button>
                      </div>

                      <div className="pl-4 border-l-2 border-primary-300">
                        <p className="text-sm text-gray-500 mb-2">Tracks under this pathway:</p>
                        <div className="flex flex-wrap gap-2 mb-3">
                          {(formData.tracks[pathway.name] || []).map((track, tIndex) => (
                            <Badge key={tIndex} variant="secondary" className="flex items-center gap-1">
                              {track}
                              <button
                                onClick={() => {
                                  const newTracks = { ...formData.tracks };
                                  newTracks[pathway.name] = newTracks[pathway.name].filter((_, i) => i !== tIndex);
                                  updateForm("tracks", newTracks);
                                }}
                                className="text-red-500 ml-1"
                              >
                                ×
                              </button>
                            </Badge>
                          ))}
                        </div>
                        <input
                          type="text"
                          placeholder="Add track (e.g. Pure Sciences) and press Enter"
                          className="w-full border rounded-lg px-4 py-2.5 text-sm"
                          onKeyDown={(e) => {
                            if (e.key === "Enter" && e.currentTarget.value.trim()) {
                              const newTracks = { ...formData.tracks };
                              if (!newTracks[pathway.name]) newTracks[pathway.name] = [];
                              newTracks[pathway.name].push(e.currentTarget.value.trim());
                              updateForm("tracks", newTracks);
                              e.currentTarget.value = "";
                            }
                          }}
                        />
                      </div>
                    </div>
                  ))}

                  <button
                    type="button"
                    onClick={() => {
                      updateForm("pathways", [...formData.pathways, { name: "" }]);
                    }}
                    className="mt-4 text-teal-700 hover:text-teal-800 text-sm font-medium flex items-center gap-1"
                  >
                    + Add New Pathway
                  </button>
                </div>

                {/* Per Grade Level Sections & Streams */}
                <div>
                  <label className="block font-semibold text-lg mb-6">Sections & Streams per Grade Level</label>
                  {gradeLevels
                    .filter(g => formData.selectedGradeLevelIds.includes(g.id))
                    .map((grade) => (
                      <div key={grade.id} className="mb-10 p-6 border rounded-2xl bg-white">
                        <h4 className="font-semibold mb-4 text-lg">{grade.name}</h4>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                          {/* Sections */}
                          <div>
                            <label className="block text-sm font-medium mb-3">Educational sections</label>
                            <div className="flex flex-wrap gap-2 mb-3">
                              {(formData.sections[grade.id] || []).map((sec, i) => (
                                <Badge key={i} variant="secondary">
                                  {sec}
                                  <button onClick={() => {
                                    const newSecs = { ...formData.sections };
                                    newSecs[grade.id] = newSecs[grade.id].filter((_, idx) => idx !== i);
                                    updateForm("sections", newSecs);
                                  }} className="ml-2 text-red-500">×</button>
                                </Badge>
                              ))}
                            </div>
                            <input
                              placeholder="Add section (e.g. Preschool, Lower Primary, Upper Primary)"
                              className="w-full border rounded-lg px-4 py-3"
                              onKeyDown={(e) => {
                                if (e.key === "Enter" && e.currentTarget.value.trim()) {
                                  const val = e.currentTarget.value.trim();
                                  const newSecs = { ...formData.sections };
                                  if (!newSecs[grade.id]) newSecs[grade.id] = [];
                                  newSecs[grade.id].push(val);
                                  updateForm("sections", newSecs);
                                  e.currentTarget.value = "";
                                }
                              }}
                            />
                          </div>

                          {/* Streams */}
                          <div>
                            <label className="block text-sm font-medium mb-3">Streams within this class</label>
                            <div className="flex flex-wrap gap-2 mb-3">
                              {(formData.streams[grade.id] || []).map((str, i) => (
                                <Badge key={i} variant="secondary" className="bg-secondary-50 text-secondary-700">
                                  {str}
                                  <button onClick={() => {
                                    const newStreams = { ...formData.streams };
                                    newStreams[grade.id] = newStreams[grade.id].filter((_, idx) => idx !== i);
                                    updateForm("streams", newStreams);
                                  }} className="ml-2 text-red-500">×</button>
                                </Badge>
                              ))}
                            </div>
                            <input
                              placeholder="Add stream (e.g. Blue, A, 10A)"
                              className="w-full border rounded-lg px-4 py-3"
                              onKeyDown={(e) => {
                                if (e.key === "Enter" && e.currentTarget.value.trim()) {
                                  const val = e.currentTarget.value.trim();
                                  const newStreams = { ...formData.streams };
                                  if (!newStreams[grade.id]) newStreams[grade.id] = [];
                                  newStreams[grade.id].push(val);
                                  updateForm("streams", newStreams);
                                  e.currentTarget.value = "";
                                }
                              }}
                            />
                          </div>
                        </div>
                      </div>
                    ))}
                </div>
              </div>
            )}

            {/* Step 6: Banking & Payment Setup */}
            {currentStep === 5 && (
              <div className="space-y-6">
                <div className="text-center mb-8">
                  <h3 className="text-xl font-semibold">Payment Details</h3>
                  <p className="text-gray-600 mt-2">These details will be displayed on admission offer letters</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <label className="text-sm font-medium">Bank Name</label>
                    <input
                      type="text"
                      value={formData.bankName}
                      onChange={(e) => updateForm("bankName", e.target.value)}
                      className="w-full px-4 py-2 border rounded-lg"
                      placeholder="e.g. KCB Bank"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium">Branch Name</label>
                    <input
                      type="text"
                      value={formData.branchName}
                      onChange={(e) => updateForm("branchName", e.target.value)}
                      className="w-full px-4 py-2 border rounded-lg"
                      placeholder="e.g. Malindi"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium">Account Name</label>
                    <input
                      type="text"
                      value={formData.bankAccountName}
                      onChange={(e) => updateForm("bankAccountName", e.target.value)}
                      className="w-full px-4 py-2 border rounded-lg"
                      placeholder="e.g. Destiny Scholars School"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium">Account Number</label>
                    <input
                      type="text"
                      value={formData.bankAccountNumber}
                      onChange={(e) => updateForm("bankAccountNumber", e.target.value)}
                      className="w-full px-4 py-2 border rounded-lg"
                      placeholder="011XXXXXXXX"
                    />
                  </div>
                  <div className="md:col-span-2 space-y-2">
                    <label className="text-sm font-medium">M-Pesa Paybill / Till Number</label>
                    <input
                      type="text"
                      value={formData.paybillNumber}
                      onChange={(e) => updateForm("paybillNumber", e.target.value)}
                      className="w-full px-4 py-2 border rounded-lg"
                      placeholder="e.g. 400222"
                    />
                  </div>
                  <div className="md:col-span-2 space-y-2">
                    <label className="text-sm font-medium">Payment Instructions</label>
                    <textarea
                      value={formData.paymentInstructions}
                      onChange={(e) => updateForm("paymentInstructions", e.target.value)}
                      className="w-full px-4 py-2 border rounded-lg min-h-[80px]"
                      placeholder="e.g. Please use student name as reference..."
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Step 7: Review & Complete */}
            {currentStep === 6 && (
              <div className="text-center py-12">
                {error && (
                  <div
                    role="alert"
                    className="mx-auto mb-8 max-w-2xl rounded-xl border border-red-300 bg-red-50 p-4 text-left text-red-900"
                  >
                    <p className="font-semibold">Setup was not completed</p>
                    <p className="mt-1 break-words text-sm">{error}</p>
                    <p className="mt-2 text-sm">
                      Your form details are preserved. Retry will reuse the school if it was already created.
                    </p>
                  </div>
                )}
                <div className="w-24 h-24 mx-auto mb-6 bg-secondary-100 rounded-full flex items-center justify-center">
                  <CheckCircle className="w-16 h-16 text-secondary-600" />
                </div>
                <h3 className="text-3xl font-bold text-gray-900 mb-4">
                  {error ? "Setup needs one more step" : "All Set! Your school is ready"}
                </h3>
                <p className="text-lg text-gray-600 max-w-2xl mx-auto mb-8">
                  {error
                    ? "The school is not marked complete yet. Resolve the issue below and retry to finish setup."
                    : "You've completed the initial setup. You can now start adding students, staff, and managing your school efficiently."}
                </p>

                <div className="bg-gray-50 rounded-xl p-6 max-w-2xl mx-auto text-left">
                  <h4 className="font-semibold mb-4">Summary</h4>
                  <div className="space-y-3 text-sm">
                    <p><span className="font-medium">School:</span> {formData.schoolName || "Not set"}</p>
                    <p><span className="font-medium">Currency:</span> {formData.currency}</p>
                    <p><span className="font-medium">Academic Year:</span> {formData.academicYearStart} – {formData.academicYearEnd}</p>
                    <p><span className="font-medium">Grading:</span> {formData.gradingSystem} (Pass: {formData.passingMark}%)</p>
                    {/* NEW Banking Summary Lines */}
                    <p><span className="font-medium">Primary Bank:</span> {formData.bankName || "Not provided"}</p>
                    <p><span className="font-medium">Account No:</span> {formData.bankAccountNumber || "N/A"}</p>
                    <p><span className="font-medium">M-Pesa Paybill:</span> {formData.paybillNumber || "N/A"}</p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleComplete}
                  disabled={isLoading}
                  aria-label={error ? "Retry school setup finalization" : "Finish setup and go to dashboard"}
                  className="mt-10 px-10 py-4 text-lg font-semibold rounded-xl shadow-md disabled:opacity-70 transition-all inline-flex items-center justify-center gap-3 mx-auto"
                  style={{ backgroundColor: "#0F766E", color: "#ffffff", border: "none" }}
                >
                  <span style={{ color: "#ffffff", fontWeight: 700 }}>
                    {isLoading ? "Finalizing..." : error ? "Retry finalization" : "Finish setup"}
                  </span>
                  <ChevronRight className="w-6 h-6" style={{ color: "#ffffff" }} />
                </button>
              </div>
            )}
          </motion.div>
        </AnimatePresence>

        {/* Navigation — inline colors so text never disappears without Tailwind */}
        {currentStep < steps.length - 1 && (
          <div className="mt-10 flex flex-col-reverse sm:flex-row justify-between gap-3">
            <button
              type="button"
              onClick={prevStep}
              disabled={currentStep === 0 || isLoading}
              aria-label="Back"
              className="px-6 py-3 font-semibold rounded-xl border disabled:opacity-50 disabled:cursor-not-allowed inline-flex items-center justify-center gap-2"
              style={{
                backgroundColor: "#ffffff",
                color: "#1f2937",
                borderColor: "#d1d5db",
              }}
            >
              <ChevronLeft className="w-5 h-5" style={{ color: "#1f2937" }} />
              <span style={{ color: "#1f2937", fontWeight: 600 }}>Back</span>
            </button>

            <button
              type="button"
              onClick={nextStep}
              disabled={isLoading}
              aria-label="Next step"
              className="px-8 py-3 font-semibold rounded-xl shadow-md disabled:opacity-70 inline-flex items-center justify-center gap-2"
              style={{
                backgroundColor: "#0F766E",
                color: "#ffffff",
                border: "none",
              }}
            >
              <span style={{ color: "#ffffff", fontWeight: 700, fontSize: "1rem" }}>
                {isLoading
                  ? "Please wait…"
                  : currentStep === steps.length - 2
                    ? "Go to finish"
                    : "Next step"}
              </span>
              <ChevronRight className="w-5 h-5" style={{ color: "#ffffff" }} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default function SetupWizardPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center">
          Loading setup...
        </div>
      }
    >
      <SetupWizardContent />
    </Suspense>
  );
}
