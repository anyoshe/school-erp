"use client";

import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";

/**
 * Lists only schools returned by /schools/my-schools/ (owner + member).
 * Switching never accepts an id that is not in that membership list.
 */
export default function SchoolSwitcher() {
  const { currentSchool, setCurrentSchool, schools } = useCurrentSchool();
  const schoolList = Array.isArray(schools) ? schools : [];

  if (schoolList.length <= 1) return null;

  return (
    <select
      value={
        currentSchool && schoolList.some((s) => s.id === currentSchool.id)
          ? currentSchool.id
          : schoolList[0]?.id || ""
      }
      onChange={(e) => {
        const school = schoolList.find((s) => s.id === e.target.value);
        if (school) setCurrentSchool(school);
      }}
      className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal-600"
      aria-label="Switch school"
      suppressHydrationWarning
    >
      {schoolList.map((school) => (
        <option key={school.id} value={school.id}>
          {school.name}
        </option>
      ))}
    </select>
  );
}
