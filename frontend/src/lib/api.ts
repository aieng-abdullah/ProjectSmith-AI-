import { createClient } from "@/lib/supabase/client";

const API_BASE = process.env.FAST_API || "http://localhost:8000";

export async function apiFetch(
  path: string,
  init: RequestInit = {}
): Promise<Response> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  const token = session?.access_token;

  return fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  });
}

export interface PlanResult {
  plan: string;
  cost: string;
  edges: string;
  prd: string;
}
