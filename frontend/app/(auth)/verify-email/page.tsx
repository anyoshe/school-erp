"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import api from "@/utils/api";
import { toast } from "sonner";
import Link from "next/link";

function VerifyEmailInner() {
  const params = useSearchParams();
  const router = useRouter();
  const [status, setStatus] = useState<"working" | "ok" | "error">("working");
  const [message, setMessage] = useState("Verifying your email…");

  useEffect(() => {
    const email = params.get("email") || "";
    const token = params.get("token") || "";
    if (!email || !token) {
      setStatus("error");
      setMessage("Missing verification link details.");
      return;
    }
    (async () => {
      try {
        await api.post("/accounts/users/verify-email/", { email, token });
        setStatus("ok");
        setMessage("Email verified. You can sign in.");
        toast.success("Email verified");
        setTimeout(() => router.replace("/login"), 1500);
      } catch (e: any) {
        setStatus("error");
        setMessage(
          e?.response?.data?.detail || "Verification failed. Request a new link after login."
        );
      }
    })();
  }, [params, router]);

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50">
      <div className="max-w-md w-full rounded-2xl border bg-white p-8 text-center shadow-sm">
        <h1 className="text-xl font-bold text-slate-900 mb-2">Email verification</h1>
        <p className={`text-sm ${status === "error" ? "text-red-600" : "text-slate-600"}`}>
          {message}
        </p>
        <Link href="/login" className="inline-block mt-6 text-sm font-semibold text-teal-800 underline">
          Back to login
        </Link>
      </div>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="min-h-screen flex items-center justify-center">Loading…</div>}>
      <VerifyEmailInner />
    </Suspense>
  );
}
