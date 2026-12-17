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
    <main className="min-h-screen flex flex-col items-center justify-center gap-6 bg-ink px-4">
      <div className="text-center">
        <h1 className="text-4xl font-normal">
          ProjectSmith <span className="accent-gradient text-transparent bg-clip-text">AI</span>
        </h1>
        <p className="mt-3 text-white/60">
          Your AI startup advisor — plan it, price it, avoid the pitfalls.
        </p>
      </div>

      <button
        onClick={signInWithGoogle}
        disabled={loading}
        className="rounded-2xl border border-hairline bg-white text-ink font-medium px-6 py-3 hover:bg-white/90 transition disabled:opacity-50"
      >
        {loading ? "Redirecting…" : "Continue with Google"}
      </button>

      {error && <p className="text-accent text-sm">{error}</p>}

      <p className="text-white/40 text-xs max-w-sm text-center">
        AI-generated plans are for ideation only — validate with real experts.
      </p>
    </main>
  );
}
