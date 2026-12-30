"use client";

import api from "@/utils/api";
import { SchoolPrintHeader } from "@/components/print/SchoolPrintHeader";
import { AcademicReportForm } from "@/components/print/ParentAcademicReport";

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { createPortal } from "react-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useCurrentSchool } from "@/contexts/CurrentSchoolContext";
import { toast } from "sonner";
import {
  TrendingUp,
  BookOpen, CalendarRange, Layers, GraduationCap, Plus, Sparkles,
  CheckCircle2, Circle, ChevronRight, Users, Loader2, ClipboardList,
  FileText, ChevronDown,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from "@/components/ui/dialog";
import {
  fetchAcademicYears, createAcademicYear, activateAcademicYear, addTerm,
  setCurrentTerm, setTermLocked, seedDefaultTerms, fetchCurrentCalendar, fetchLearnerProgress,
  fetchGradeLevels, createGradeLevel, createSection, setEducationalSection, createStream,
  fetchClassRegister, assignStudentsToSection,
  fetchSubjects, createSubject, fetchCurricula,
  fetchGradeSubjects, assignSubjectToGrade, removeGradeSubject,
  seedSubjectMap, mapDefaultSubjectsForGrade,
  rolloverAcademicYear, promoteClass, fetchStudentsByGrade,
  fetchCurriculumTemplates, adoptCurriculumTemplate,
  type AcademicYear, type GradeLevel, type CurriculumTemplate, type Term,
  type ClassRegisterStudent, type Subject, type GradeSubject,
  fetchTeachers, syncTeachersFromUsers, fetchTeacherCoverage, assignSubjectTeacher, removeSubjectTeacher, updateSection, assignTeacherAllSubjects,
  fetchReportCard, fetchClassReportCards, type ReportCard, fetchMarksMatrix, saveMarksMatrix, downloadMarksCsvTemplate, importMarksCsv, prepareGradeAssessments, type MarksMatrix,
} from "../services";
import { getApiErrorDetail, gradeLabelFor, type Tab } from "../utils";
import {
  Empty,
  GradeSelect,
  PortalSelectMenu,
  ReadinessRing,
  SubjectSelect,
  TabIcon,
  useMenuPosition,
} from "./shared";

import { AdoptCurriculumPanel } from "./AdoptCurriculumPanel";

const STANDARD_SECTIONS = [
  "Pre School",
  "Lower Primary",
  "Upper Primary",
  "Junior School",
  "Senior School",
] as const;

function suggestSection(g: { education_level?: string | null }) {
  const level = (g.education_level || "").toUpperCase();
  if (level.includes("PRE")) return "Pre School";
  if (level.includes("LOWER")) return "Lower Primary";
  if (level.includes("UPPER")) return "Upper Primary";
  if (level.includes("JUNIOR")) return "Junior School";
  if (level.includes("SENIOR")) return "Senior School";
  return "Lower Primary";
}

export function ClassesPanel({
  grades, curricula, loading, onRefresh,
}: {
  grades: GradeLevel[];
  curricula: { id: number; name: string }[];
  loading: boolean;
  onRefresh: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [sectionFor, setSectionFor] = useState<GradeLevel | null>(null);
  const [streamFor, setStreamFor] = useState<GradeLevel | null>(null);
  const [form, setForm] = useState({
    name: "", short_name: "", order: 1, education_level: "PRIMARY", curriculum: 0,
  });
  const [secName, setSecName] = useState("Lower Primary");
  const [streamName, setStreamName] = useState("");
  const [streamCapacity, setStreamCapacity] = useState("40");
  const [register, setRegister] = useState<{
    grade: GradeLevel;
    streamId?: number | null;
    streamName?: string | null;
  } | null>(null);
  const [roster, setRoster] = useState<ClassRegisterStudent[]>([]);
  const [rosterLoading, setRosterLoading] = useState(false);
  const [rosterMeta, setRosterMeta] = useState<{ count: number; title: string }>({ count: 0, title: "" });
  const [teachers, setTeachers] = useState<
    { id: string; full_name?: string; user_email?: string }[]
  >([]);
  const [savingTeacher, setSavingTeacher] = useState<number | null>(null);

  useEffect(() => {
    fetchTeachers()
      .then((list) => setTeachers(list))
      .catch(() => setTeachers([]));
  }, []);

  const setClassTeacher = async (sectionId: number, teacherId: string) => {
    setSavingTeacher(sectionId);
    try {
      await updateSection(sectionId, {
        class_teacher: teacherId ? teacherId : null,
      });
      toast.success(teacherId ? "Class teacher saved" : "Class teacher cleared");
      onRefresh();
    } catch {
      toast.error("Could not set class teacher");
    } finally {
      setSavingTeacher(null);
    }
  };

  const createMut = useMutation({
    mutationFn: () =>
      createGradeLevel({
        ...form,
        curriculum: form.curriculum || curricula[0]?.id,
      }),
    onSuccess: () => {
      toast.success("Grade level created");
      setOpen(false);
      onRefresh();
    },
    onError: () => toast.error("Could not create grade level"),
  });

  const secMut = useMutation({
    mutationFn: () => setEducationalSection(sectionFor!.id, secName.trim()),
    onSuccess: () => {
      toast.success("Educational section set for this grade");
      setSectionFor(null);
      onRefresh();
    },
    onError: (err: any) => {
      const d = err?.response?.data;
      const msg =
        (typeof d?.detail === "string" && d.detail) ||
        d?.name?.[0] ||
        d?.grade_level?.[0] ||
        err?.message ||
        "Could not set section for this grade";
      toast.error(String(msg));
    },
  });

  const streamMut = useMutation({
    mutationFn: () =>
      createStream({
        grade_level: streamFor!.id,
        name: streamName.trim(),
        capacity: streamCapacity.trim() ? Number(streamCapacity) : undefined,
      }),
    onSuccess: () => {
      toast.success("Stream added");
      setStreamFor(null);
      setStreamName("");
      setStreamCapacity("40");
      onRefresh();
    },
    onError: () => toast.error("Could not add stream"),
  });

  const sectionAssignMut = useMutation({
    mutationFn: (payload: {
      grade_level_id: number;
      section_id?: number;
      stream_id?: number;
      only_unassigned?: boolean;
    }) => assignStudentsToSection(payload),
    onSuccess: (data) => {
      toast.success(
        data.updated
          ? `Moved ${data.updated} learner(s) into stream ${data.stream || data.section}`
          : "No learners needed updating"
      );
      onRefresh();
    },
    onError: (err: any) => {
      toast.error(err?.response?.data?.detail || "Could not assign stream");
    },
  });

  const openRegister = async (
    grade: GradeLevel,
    streamId?: number | null,
    streamName?: string | null
  ) => {
    setRegister({ grade, streamId, streamName });
    setRosterLoading(true);
    setRoster([]);
    try {
      const data = await fetchClassRegister({
        grade_level: grade.id,
        stream: streamId,
      });
      setRoster(data.students || []);
      setRosterMeta({
        count: data.count || 0,
        title: (data.stream || data.section)
          ? `${data.grade.name} — ${(data.stream || data.section)!.name}`
          : data.grade.name,
      });
    } catch {
      toast.error("Could not load class register");
    } finally {
      setRosterLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap justify-between items-center gap-2">
        <p className="text-textMuted text-sm">
          Grades, educational sections & streams are where learners sit. Open a register to see who is enrolled.
        </p>
        <Button className="bg-primary hover:bg-primary-700" onClick={() => setOpen(true)} disabled={!curricula.length}>
          <Plus className="h-4 w-4 mr-2" /> Grade level
        </Button>
      </div>
      {!curricula.length && (
          <p className="text-sm text-amber-800 bg-amber-50 border border-amber-100 rounded-xl px-4 py-3">
          Add a curriculum first (often done during onboarding), then create grade levels.
        </p>
      )}
      {loading ? (
        <div className="h-32 animate-pulse bg-stone-100 rounded-2xl" />
      ) : grades.length === 0 ? (
        <Empty hint="Adopt an academic system first (CBC / 8-4-4) — grades load automatically" />
      ) : (
        <div className="grid md:grid-cols-2 gap-3">
          {grades.slice().sort((a, b) => a.order - b.order).map((g) => {
            const sections = (g.sections || []).filter((section) => section.is_active);
            const streams = g.streams || [];
            const total = g.student_count ?? 0;
            return (
              <Card key={g.id} className="border-border rounded-2xl overflow-hidden">
                <CardContent className="p-4 space-y-3">
                  <div className="flex justify-between items-start gap-2">
                    <div>
                      <p className="font-semibold text-textPrimary text-lg">{g.name}</p>
                      <p className="text-xs text-textMuted capitalize">
                        {(g.education_level || "").toLowerCase().replace(/_/g, " ") || "Grade"}
                        {g.curriculum_name ? ` · ${g.curriculum_name}` : ""}
                      </p>
                    </div>
                    <Badge variant="secondary" className="bg-primary-50 text-primary-900 border-0">
                      <Users className="h-3 w-3 mr-1" />
                      {total} learners
                    </Badge>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {sections.length === 0 ? (
                        <span className="text-xs text-amber-800 bg-amber-50 border border-amber-100 px-2 py-0.5 rounded-full">
                        No educational section yet — use Set educational section
                      </span>
                    ) : (
                      sections.slice(0, 1).map((s) => (
                        <div
                          key={s.id}
                          className="flex flex-col gap-1 rounded-xl border border-border bg-white px-2.5 py-1.5 min-w-[9rem]"
                        >
                          <button
                            type="button"
                            onClick={() => openRegister(g, s.id, s.name)}
                            className="text-left text-xs hover:text-primary transition-colors"
                          >
                            <span className="font-medium">{s.name}</span>
                            <span className="text-muted-foreground ml-1">
                              {s.student_count ?? 0}
                            </span>
                          </button>
                          <select
                            className="h-7 text-[11px] rounded-md border border-input bg-background px-1 max-w-[12rem]"
                            value={s.class_teacher ? String(s.class_teacher) : ""}
                            disabled={savingTeacher === s.id}
                            onChange={(e) => setClassTeacher(s.id, e.target.value)}
                            title="Class / form teacher"
                          >
                            <option value="">Class teacher…</option>
                            {teachers.map((tch) => (
                              <option key={tch.id} value={tch.id}>
                                {tch.full_name || tch.user_email || tch.id}
                              </option>
                            ))}
                          </select>
                          {s.class_teacher_name ? (
                            <span className="text-[10px] text-emerald-700 truncate">
                              {s.class_teacher_name}
                            </span>
                          ) : (
                            <span className="text-[10px] text-amber-700">No class teacher</span>
                          )}
                        </div>
                      ))
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2 pt-1">
                    <Button size="sm" variant="outline" onClick={() => openRegister(g, null, null)}>
                      Class register (all streams)
                    </Button>
                    {sections.length === 0 ? <Button size="sm" variant="outline" onClick={() => { setSectionFor(g); setSecName(suggestSection(g)); }}><Plus className="h-3.5 w-3.5 mr-1" /> Set educational section</Button> : null}
                    <Button size="sm" variant="outline" onClick={() => setStreamFor(g)}>
                      <Plus className="h-3.5 w-3.5 mr-1" /> Stream
                    </Button>
                    <Button size="sm" variant="ghost" className="text-primary" onClick={() => { setSectionFor(g); setSecName(suggestSection(g)); }}>{sections.length ? "Change educational section" : "Set educational section"}</Button>
                  </div>
                  <div className="flex flex-wrap gap-1.5 items-center text-xs">
                    <span className="font-medium text-muted-foreground">Streams:</span>
                    {streams.length ? streams.map((stream: any) => (
                      <button
                        key={stream.id}
                        type="button"
                        className="inline-flex"
                        onClick={() => openRegister(g, stream.id, stream.name)}
                        title="Open class register for this stream"
                      >
                        <Badge variant="outline" className="cursor-pointer hover:bg-primary/10">
                          {stream.name}
                          {stream.capacity != null ? ` · ${stream.student_count ?? 0}/${stream.capacity}` : (stream.student_count != null ? ` · ${stream.student_count}` : "")}
                        </Badge>
                      </button>
                    )) : <span className="text-muted-foreground">None — add streams for class groups &amp; capacity</span>}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* New grade */}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="w-[calc(100%-1.25rem)] rounded-2xl sm:max-w-md">
          <DialogHeader><DialogTitle>New grade level</DialogTitle></DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <Label>Name</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Grade 1" />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <Label>Short name</Label>
                <Input value={form.short_name} onChange={(e) => setForm({ ...form, short_name: e.target.value })} placeholder="G1" />
              </div>
              <div>
                <Label>Order</Label>
                <Input type="number" value={form.order} onChange={(e) => setForm({ ...form, order: Number(e.target.value) })} />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button className="bg-primary" disabled={createMut.isPending} onClick={() => createMut.mutate()}>Create</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* New section */}
      <Dialog open={!!sectionFor} onOpenChange={(v) => !v && setSectionFor(null)}>
        <DialogContent className="w-[calc(100%-1.25rem)] rounded-2xl sm:max-w-md">
          <DialogHeader><DialogTitle>Educational section for {sectionFor?.name}</DialogTitle><p className="text-sm text-muted-foreground">Sections represent educational stages and have no capacity limit. Use streams for class groups and capacity.</p></DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <Label>Choose the educational section for this grade</Label>
              <select className="w-full h-10 rounded-md border border-input bg-background px-3" value={secName} onChange={(e) => setSecName(e.target.value)}>
                {STANDARD_SECTIONS.map((name) => (
                  <option key={name} value={name}>{name}</option>
                ))}
              </select>
              <p className="text-xs text-muted-foreground mt-2">
                Example: set Grade 1, 2 and 3 each to &quot;Lower Primary&quot; so they share that educational stage.
                Capacity is not set here — use streams for class size.
              </p>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setSectionFor(null)}>Cancel</Button>
            <Button className="bg-primary" disabled={secMut.isPending || !secName.trim()} onClick={() => secMut.mutate()}>Set educational section</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={!!streamFor} onOpenChange={(v) => !v && setStreamFor(null)}>
        <DialogContent className="w-[calc(100%-1.25rem)] rounded-2xl sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Stream (class group) for {streamFor?.name}</DialogTitle>
            <p className="text-sm text-muted-foreground">
              Streams split one grade into classes (e.g. Grade 1 East &amp; West). Set capacity per stream (e.g. 40). Educational stages like Lower Primary are sections, not streams.
            </p>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <Label>Stream name</Label>
              <Input value={streamName} onChange={(e) => setStreamName(e.target.value)} placeholder="A, Blue, East…" />
            </div>
            <div>
              <Label>Capacity (max learners)</Label>
              <Input
                type="number"
                min={1}
                value={streamCapacity}
                onChange={(e) => setStreamCapacity(e.target.value)}
                placeholder="40"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setStreamFor(null)}>Cancel</Button>
            <Button className="bg-primary" disabled={streamMut.isPending || !streamName.trim()} onClick={() => streamMut.mutate()}>Add stream</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Class register */}
      <Dialog open={!!register} onOpenChange={(v) => !v && setRegister(null)}>
        <DialogContent className="w-[calc(100%-1.25rem)] rounded-2xl sm:max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>
              Class register — {rosterMeta.title || register?.grade.name}
              {register?.streamName ? "" : register ? " (all streams)" : ""}
            </DialogTitle>
          </DialogHeader>
          {rosterLoading ? (
            <div className="flex items-center gap-2 py-10 justify-center text-muted-foreground">
              <Loader2 className="h-5 w-5 animate-spin" /> Loading roster…
            </div>
          ) : roster.length === 0 ? (
            <div className="py-8 text-center text-sm text-muted-foreground">
              No learners placed in this class yet. Enrolled students with this grade appear here.
            </div>
          ) : (
            <div className="space-y-2">
              <p className="text-sm text-muted-foreground">{rosterMeta.count} learner(s)</p>
              <div className="overflow-x-auto rounded-xl border">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-left text-xs uppercase text-muted-foreground">
                    <tr>
                      <th className="px-3 py-2">Adm #</th>
                      <th className="px-3 py-2">Name</th>
                      <th className="px-3 py-2">Section</th>
                      <th className="px-3 py-2">Stream</th>
                      <th className="px-3 py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {roster.map((s) => (
                      <tr key={s.id} className="border-t">
                        <td className="px-3 py-2 font-mono text-xs">{s.admission_number || "—"}</td>
                        <td className="px-3 py-2 font-medium">{s.full_name}</td>
                        <td className="px-3 py-2">{s.section_name || "—"}</td>
                        <td className="px-3 py-2">{s.stream_name || "—"}</td>
                        <td className="px-3 py-2">
                          <Badge variant="secondary" className="text-[10px]">
                            {s.status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          <DialogFooter className="flex-col sm:flex-row gap-2 sm:justify-between items-stretch sm:items-center">
            <div className="flex flex-wrap gap-2">
              {register &&
                (register.grade.streams || []).map((st: any) => (
                  <Button
                    key={`reg-assign-${st.id}`}
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={sectionAssignMut.isPending}
                    onClick={() => {
                      const onlyUnassigned = !register.streamId;
                      const msg = onlyUnassigned
                        ? `Assign all ${register.grade.name} learners with no stream to "${st.name}"?`
                        : `Move all learners in this register view into stream "${st.name}"?`;
                      if (!confirm(msg)) return;
                      sectionAssignMut.mutate(
                        {
                          grade_level_id: register.grade.id,
                          stream_id: st.id,
                          only_unassigned: onlyUnassigned,
                        },
                        {
                          onSuccess: () => {
                            openRegister(
                              register.grade,
                              register.streamId,
                              register.streamName
                            );
                          },
                        }
                      );
                    }}
                  >
                    {sectionAssignMut.isPending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />
                    ) : null}
                    Assign to {st.name}
                  </Button>
                ))}
            </div>
            <Button variant="outline" onClick={() => setRegister(null)}>
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}



