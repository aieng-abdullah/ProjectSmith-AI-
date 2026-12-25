"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function signInWithGoogle() {
    setLoading(true);
    setError(null);
    const supabase = createClient();
    const { error: oauthError } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/auth/callback`,
      },
    });
    if (oauthError) {
      setError(oauthError.message);
      setLoading(false);
      router.push("/login");
    }
  }

  return (
    <main className="relative flex min-h-screen flex-col items-center justify-center gap-6 overflow-hidden bg-background px-4">
      <div className="pointer-events-none absolute left-1/2 top-0 h-[60vh] w-[min(140vw,1200px)] -translate-x-1/2 -translate-y-1/3 hero-glow" />

      <div className="relative z-10 animate-fade-in text-center">
        <p className="mb-2 text-sm font-medium uppercase tracking-wider text-cta">
          AI planning studio
        </p>
        <h1 className="text-4xl font-bold uppercase leading-tight tracking-tight text-foreground">
          ProjectSmith <span className="text-cta">AI</span>
        </h1>
        <p className="mt-3 text-body">Plan it, price it, avoid the pitfalls.</p>
      </div>

      <button
        onClick={signInWithGoogle}
        disabled={loading}
        className="btn-primary relative z-10 animate-fade-in"
        style={{ animationDelay: "80ms" }}
      >
        {loading ? "Redirecting..." : "Continue with Google"}
      </button>

      {error && (
        <p className="relative z-10 animate-fade-in text-sm text-cta">{error}</p>
      )}

      <p className="relative z-10 max-w-sm text-center text-xs text-muted">
        AI-generated plans are for ideation only — validate with real experts.
      </p>
    </main>
  );
}
