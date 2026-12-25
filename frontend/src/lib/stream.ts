import { createClient } from "@/lib/supabase/client";

const API_BASE = process.env.FAST_API || "http://localhost:8000";

export interface StreamEvent {
  node: string;
  status: "started" | "done" | "delta";
  data?: Record<string, unknown>;
}

async function authHeaders(): Promise<Record<string, string>> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  const token = session?.access_token;
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

export async function streamPlan(
  body: { thread_id: string; message: string; conversation: string },
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const resp = await fetch(`${API_BASE}/plan/stream`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(body),
    signal,
  });

  if (!resp.ok || !resp.body) {
    throw new Error(`stream failed: ${resp.status}`);
  }

  await readNdjson(resp, onEvent);
}

export async function streamChat(
  body: { thread_id: string; message: string; conversation?: string },
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const resp = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(body),
    signal,
  });

  if (!resp.ok || !resp.body) {
    throw new Error(`chat stream failed: ${resp.status}`);
  }

  await readNdjson(resp, onEvent);
}

async function readNdjson(
  resp: Response,
  onEvent: (event: StreamEvent) => void
): Promise<void> {
  if (!resp.body) {
    throw new Error("empty stream body");
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (!line.trim()) continue;
      onEvent(JSON.parse(line) as StreamEvent);
    }
  }
}
