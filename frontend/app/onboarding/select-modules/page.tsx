"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import api from "@/utils/api";
import { getCurrentUser } from "@/utils/api";

import {
  Users,
  BookOpen,
  DollarSign,
  Calendar,
  Library,
  GraduationCap,
  FileText,
  BarChart3,
  ChevronRight,
  Check,
  Settings,
  Book,
} from "lucide-react";

// Define module shape with strict types
interface Module {
  id: string;           // UUID from backend
  title: string;
  description: string;
  icon: React.ReactNode;
  color: keyof typeof colorMap; // Restrict to valid keys
}

const colorMap = {
  blue: { bg: "bg-primary-100", hover: "hover:bg-primary-200", selected: "bg-primary", ring: "ring-primary" },
  indigo: { bg: "bg-primary-100", hover: "hover:bg-primary-200", selected: "bg-primary", ring: "ring-primary" },
  emerald: { bg: "bg-secondary-100", hover: "hover:bg-secondary-200", selected: "bg-secondary", ring: "ring-secondary" },
  purple: { bg: "bg-primary-100", hover: "hover:bg-primary-200", selected: "bg-primary", ring: "ring-primary" },
  amber: { bg: "bg-amber-100", hover: "hover:bg-amber-200", selected: "bg-amber-500", ring: "ring-amber-500" },
  rose: { bg: "bg-rose-100", hover: "hover:bg-rose-200", selected: "bg-rose-600", ring: "ring-rose-500" },
  teal: { bg: "bg-teal-100", hover: "hover:bg-teal-200", selected: "bg-teal-600", ring: "ring-teal-500" },
  cyan: { bg: "bg-cyan-100", hover: "hover:bg-cyan-200", selected: "bg-cyan-600", ring: "ring-cyan-500" },
} as const;

// Icons mapping for all modules
const iconMap: Record<string, React.ReactNode> = {
  students: <Users className="w-8 h-8" />,
  admissions: <GraduationCap className="w-8 h-8" />,
  finance: <DollarSign className="w-8 h-8" />,
  academics: <BookOpen className="w-8 h-8" />,
  attendance: <Calendar className="w-8 h-8" />,
  library: <Library className="w-8 h-8" />,
  reports: <BarChart3 className="w-8 h-8" />,
  hr: <FileText className="w-8 h-8" />,
  events: <Calendar className="w-8 h-8" />,
  health: <Book className="w-8 h-8" />,
  parent_portal: <Users className="w-8 h-8" />,
  alumni: <Users className="w-8 h-8" />,
  transport: <Users className="w-8 h-8" />,
  elearning: <BookOpen className="w-8 h-8" />,
  inventory: <BookOpen className="w-8 h-8" />,
  procurement: <BookOpen className="w-8 h-8" />,
};

export default function SelectModulesPage() {
  const router = useRouter();
  const [modules, setModules] = useState<Module[]>([]);
  const [selectedModuleIds, setSelectedModuleIds] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingData, setIsLoadingData] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [schoolId, setSchoolId] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      setIsLoadingData(true);
      setLoadError(null);
      try {
        const schoolRes = await api.get("/schools/active/");
        setSchoolId(schoolRes.data.id);

        const modulesRes = await api.get("/modules/");
        const formattedModules: Module[] = modulesRes.data.map((m: any) => ({
          id: m.id.toString(),
          title: m.name,
          description: `Manage ${m.name.toLowerCase()} features`,
          icon: iconMap[m.code] || <Settings className="w-8 h-8" />,
          color: Object.keys(colorMap)[Math.floor(Math.random() * Object.keys(colorMap).length)] as keyof typeof colorMap,
        }));

        setModules(formattedModules);
      } catch (error) {
        console.error("Failed to load data:", error);
        setLoadError(
          error instanceof Error
            ? error.message
            : "Could not load your school modules. Please reload and try again."
        );
      } finally {
        setIsLoadingData(false);
      }
    };

    fetchData();
  }, [router]);

  const toggleModule = (id: string) => {
    setSelectedModuleIds((prev) =>
      prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]
    );
  };

  const handleContinue = async () => {
    if (!schoolId || selectedModuleIds.length === 0) {
      alert("Please select at least one module");
      return;
    }

    setIsLoading(true);

    try {
      await api.patch(`/schools/${schoolId}/`, {
        module_ids: selectedModuleIds,
      });

      await getCurrentUser(true);
      window.location.href = "/dashboard";
    } catch (error: any) {
      console.error("Failed to save modules:", error);
      alert(error.response?.data?.detail || "Could not save modules. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-50 via-white to-primary-50">
      <div className="max-w-6xl mx-auto px-4 py-8 sm:py-12 lg:py-16">
        {/* Progress Indicator */}
        <div className="mb-10 text-center">
          <div className="flex items-center justify-center gap-3 mb-6">
            <div className="flex items-center">
              <div className="w-10 h-10 rounded-full bg-primary text-white flex items-center justify-center font-bold">1</div>
              <div className="w-20 h-1 bg-primary"></div>
            </div>
            <div className="w-10 h-10 rounded-full bg-primary text-white flex items-center justify-center font-bold">2</div>
          </div>
          <p className="text-sm text-gray-600">Final step: Select Modules</p>
        </div>

        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center mb-12"
        >
          <h1 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
            Choose Your School Modules
          </h1>
          <p className="text-lg text-gray-600 max-w-3xl mx-auto">
            Select the features your institution needs. You can always enable or disable modules later from settings.
          </p>
        </motion.div>

        {loadError && (
          <div
            role="alert"
            className="mb-8 rounded-xl border border-red-200 bg-red-50 p-4 text-center text-sm text-red-800"
          >
            <p>{loadError}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-3 font-semibold underline"
            >
              Reload and try again
            </button>
          </div>
        )}

        {/* Modules Grid */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.2 }}
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6 mb-12"
        >
          {isLoadingData ? (
            <p className="col-span-full py-12 text-center text-gray-600" role="status">
              Loading school modules...
            </p>
          ) : modules.map((module) => {
            const isSelected = selectedModuleIds.includes(module.id);
            const colors = colorMap[module.color];

            return (
              <motion.button
                key={module.id}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => toggleModule(module.id)}
                className={`relative p-6 rounded-2xl border-2 transition-all duration-300 text-left group ${
                  isSelected
                    ? `border-transparent ring-4 ${colors.ring} ${colors.selected} text-white shadow-xl`
                    : "border-gray-200 bg-white hover:border-gray-300 hover:shadow-md"
                }`}
              >
                {isSelected && (
                  <div className="absolute top-4 right-4">
                    <div className="w-8 h-8 rounded-full bg-white text-secondary-600 flex items-center justify-center shadow-sm">
                      <Check className="w-5 h-5" />
                    </div>
                  </div>
                )}

                <div
                  className={`inline-flex p-4 rounded-xl mb-4 transition-colors ${
                    isSelected ? "bg-white/20" : colors.bg
                  } group-hover:bg-opacity-90`}
                >
                  <div className={isSelected ? "text-white" : `text-${module.color}-600`}>
                    {module.icon}
                  </div>
                </div>

                <h3 className={`text-lg font-bold mb-2 transition-colors ${isSelected ? "text-white" : "text-gray-900 group-hover:text-gray-800"}`}>
                  {module.title}
                </h3>
                <p className={`text-sm transition-colors ${isSelected ? "text-white/80" : "text-gray-600 group-hover:text-gray-700"}`}>
                  {module.description}
                </p>
              </motion.button>
            );
          })}
        </motion.div>

        {/* Action Bar */}
        <div className="fixed bottom-0 left-0 right-0 z-50 border-t border-gray-200 bg-white px-4 py-4 shadow-lg sm:px-6 lg:px-8">
          <div className="mx-auto flex max-w-6xl flex-col-reverse items-stretch gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
            <div>
              <p className="text-sm text-gray-600" aria-live="polite">
                <span className="font-semibold">{selectedModuleIds.length}</span> module
                {selectedModuleIds.length !== 1 ? "s" : ""} selected
              </p>
              <p className="hidden text-xs text-gray-500 sm:block">
                {selectedModuleIds.length === 0
                  ? "Select at least one module to finish setup."
                  : "Finish setup to open your school dashboard."}
              </p>
            </div>

            <button
              type="button"
              onClick={handleContinue}
              disabled={
                selectedModuleIds.length === 0 ||
                isLoading ||
                isLoadingData ||
                !schoolId
              }
              className={`flex w-full items-center justify-center gap-2 rounded-xl border px-4 py-3 text-sm font-bold shadow-lg transition-colors sm:w-auto sm:px-8 sm:text-base ${
                selectedModuleIds.length === 0 ||
                isLoading ||
                isLoadingData ||
                !schoolId
                  ? "cursor-not-allowed border-slate-300 bg-slate-200 text-slate-700"
                  : "border-primary bg-primary text-primary-foreground hover:bg-primary/90"
              }`}
            >
              {isLoading ? (
                "Saving modules..."
              ) : (
                <>
                  Finish Setup &amp; Go to Dashboard
                  <ChevronRight className="h-5 w-5 shrink-0" />
                </>
              )}
            </button>
          </div>
        </div>

        <div className="h-24" />
      </div>
    </div>
  );
}
