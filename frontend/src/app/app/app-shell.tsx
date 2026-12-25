"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { apiFetch, type PlanResult } from "@/lib/api";
import { streamPlan, type StreamEvent } from "@/lib/stream";

const PLAN_TRIGGERS = [
  "plan it",
  "plan this",
  "build it",
  "let's plan",
  "lets plan",
  "go",
  "start planning",
];

const NODE_LABELS: Record<string, string> = {
  planner: "Planner",
  cost: "Cost",
  edge_case: "Edges",
  doc: "PRD",
};

interface ChatMsg {
  role: "user" | "assistant";
  content: string;
}

interface Thread {
  id: string;
  title: string;
  messages: ChatMsg[];
  planResult: PlanResult | null;
  createdAt: number;
}

type NodeState = "waiting" | "running" | "done";

function newThread(): Thread {
  return {
    id: crypto.randomUUID(),
    title: "New project",
    messages: [],
    planResult: null,
    createdAt: Date.now(),
  };
}

function isPlanTrigger(text: string): boolean {
  const lower = text.toLowerCase();
  return PLAN_TRIGGERS.some((t) => lower.includes(t));
}

function storageKey(userId: string): string {
  return `ps_threads_${userId}`;
}

export default function AppShell({ email }: { email: string }) {
  const router = useRouter();
  const supabase = createClient();

  const [threads, setThreads] = useState<Thread[]>([]);
  const [activeId, setActiveId] = useState<string>("");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [nodeState, setNodeState] = useState<Record<string, NodeState>>({});
  const [activeTab, setActiveTab] = useState<keyof PlanResult>("plan");
  const [showMemory, setShowMemory] = useState(false);
  const [memories, setMemories] = useState<string[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const active = threads.find((t) => t.id === activeId) ?? null;

  useEffect(() => {
    const raw = localStorage.getItem(storageKey(email));
    if (raw) {
      try {
        const parsed = JSON.parse(raw) as Thread[];
        setThreads(parsed);
        if (parsed.length > 0) setActiveId(parsed[0].id);
      } catch {
        setThreads([]);
      }
    }
    if (localStorage.getItem(storageKey(email)) === null) {
      const t = newThread();
      setThreads([t]);
      setActiveId(t.id);
    }
  }, [email]);

  const persist = useCallback(
    (next: Thread[]) => {
      setThreads(next);
      localStorage.setItem(storageKey(email), JSON.stringify(next));
    },
    [email]
  );

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [active?.messages.length, active?.planResult]);

  function updateActive(mutator: (t: Thread) => Thread) {
    persist(threads.map((t) => (t.id === activeId ? mutator(t) : t)));
  }

  async function logout() {
    await supabase.auth.signOut();
    router.push("/login");
  }

  async function openMemory() {
    setShowMemory(true);
    const resp = await apiFetch("/memory");
    if (resp.ok) {
      const body = (await resp.json()) as { memories: { content: string }[] };
      setMemories(body.memories.map((m) => m.content));
    }
  }

  function startNewProject() {
    const t = newThread();
    persist([t, ...threads]);
    setActiveId(t.id);
    setNodeState({});
    setStreamError(null);
  }

  async function runPlan(message: string, thread: Thread) {
    setStreamError(null);
    setNodeState({
      planner: "waiting",
      cost: "waiting",
      edge_case: "waiting",
      doc: "waiting",
    });
    setActiveTab("plan");
    const acc: PlanResult = { plan: "", cost: "", edges: "", prd: "" };

    const handleEvent = (ev: StreamEvent) => {
      if (!(ev.node in NODE_LABELS)) return;
      if (ev.status === "started") {
        setNodeState((s) => ({ ...s, [ev.node]: "running" }));
      } else if (ev.status === "done") {
        setNodeState((s) => ({ ...s, [ev.node]: "done" }));
        const data = ev.data ?? {};
        for (const key of ["plan", "cost", "edges", "prd"] as const) {
          if (key in data) acc[key] = String(data[key]);
        }
        updateActive((t) => ({ ...t, planResult: { ...acc } }));
      }
    };

    try {
      await streamPlan(
        {
          thread_id: thread.id,
          message,
          conversation: message,
        },
        handleEvent
      );
      if (!acc.plan && !acc.cost && !acc.edges && !acc.prd) {
        throw new Error("empty stream");
      }
    } catch {
      setStreamError("Live stream unavailable — used standard plan.");
      const resp = await apiFetch("/plan", {
        method: "POST",
        body: JSON.stringify({
          thread_id: thread.id,
          message,
          conversation: message,
        }),
      });
      if (!resp.ok) throw new Error(`plan failed: ${resp.status}`);
      const body = (await resp.json()) as PlanResult;
      setNodeState({
        planner: "done",
        cost: "done",
        edge_case: "done",
        doc: "done",
      });
      updateActive((t) => ({ ...t, planResult: body }));
    }
  }

  async function send() {
    const message = input.trim();
    if (!message || busy || !active) return;
    setInput("");
    setBusy(true);

    const withUser: Thread = {
      ...active,
      messages: [...active.messages, { role: "user", content: message }],
      title:
        active.messages.length === 0
          ? message.slice(0, 32) + (message.length > 32 ? "..." : "")
          : active.title,
    };
    persist(threads.map((t) => (t.id === activeId ? withUser : t)));

    try {
      if (isPlanTrigger(message)) {
        const context = withUser.messages
          .map(
            (m) => `${m.role === "user" ? "User" : "ProjectSmith"}: ${m.content}`
          )
          .join("\n");
        await runPlan(context, withUser);
      } else {
        const resp = await apiFetch("/chat", {
          method: "POST",
          body: JSON.stringify({
            thread_id: withUser.id,
            message,
          }),
        });
        if (!resp.ok) throw new Error(`chat failed: ${resp.status}`);
        const body = (await resp.json()) as { response: string };
        persist(
          threads.map((t) =>
            t.id === activeId
              ? {
                  ...t,
                  messages: [
                    ...t.messages,
                    { role: "assistant" as const, content: body.response },
                  ],
                }
              : t
          )
        );
      }
    } catch (err) {
      const text =
        err instanceof Error ? err.message : "Unexpected error talking to backend.";
      persist(
        threads.map((t) =>
          t.id === activeId
            ? {
                ...t,
                messages: [
                  ...t.messages,
                  { role: "assistant" as const, content: `Error: ${text}` },
                ],
              }
            : t
        )
      );
    } finally {
      setBusy(false);
    }
  }

  async function downloadPdf() {
    if (!active?.planResult) return;
    const resp = await apiFetch("/plan/export", {
      method: "POST",
      body: JSON.stringify({
        ...active.planResult,
        idea: active.title,
      }),
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "project_brief.pdf";
    a.click();
    URL.revokeObjectURL(url);
  }

  function downloadMarkdown() {
    if (!active?.planResult) return;
    const blob = new Blob([active.planResult.prd], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "project_brief.md";
    a.click();
    URL.revokeObjectURL(url);
  }

  const tabs: { key: keyof PlanResult; label: string }[] = [
    { key: "plan", label: "Plan" },
    { key: "cost", label: "Cost" },
    { key: "edges", label: "Risks" },
    { key: "prd", label: "PRD" },
  ];

  return (
    <div className="flex h-screen bg-background text-foreground">
      <aside className="flex w-72 shrink-0 flex-col border-r border-white/10 bg-surface/40">
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-3.5">
          <span className="text-base font-medium tracking-tight">
            ProjectSmith <span className="text-cta">AI</span>
          </span>
          <button
            onClick={logout}
            title="Log out"
            className="btn-ghost"
            aria-label="Log out"
          >
            Log out
          </button>
        </div>

        <div className="space-y-2 border-b border-white/10 p-3">
          <button onClick={startNewProject} className="btn-primary w-full !py-2.5">
            New Project
          </button>
          <button onClick={openMemory} className="btn-ghost w-full !py-2.5 !text-sm">
            Memory
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          <p className="px-2 pb-1 text-xs font-medium uppercase tracking-wider text-muted">
            Threads
          </p>
          {threads.map((t) => (
            <button
              key={t.id}
              onClick={() => {
                setActiveId(t.id);
                setNodeState({});
                setStreamError(null);
              }}
              className={`w-full truncate rounded-md px-3 py-2 text-left text-sm transition ${
                t.id === activeId
                  ? "bg-white/10 text-white"
                  : "text-body hover:bg-white/5 hover:text-white"
              }`}
            >
              {t.title}
            </button>
          ))}
        </nav>

        <div className="truncate border-t border-white/10 px-4 py-3 text-xs text-muted">
          {email}
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-white/10 px-6 py-3">
          <h1 className="truncate text-base font-medium tracking-tight">
            {active?.title ?? "New project"}
          </h1>
          {active?.planResult && (
            <div className="flex shrink-0 gap-2">
              <button onClick={downloadPdf} className="btn-ghost">
                Download PDF
              </button>
              <button onClick={downloadMarkdown} className="btn-ghost">
                Markdown
              </button>
            </div>
          )}
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto px-6 py-4">
          {active?.messages.map((m, i) => (
            <div
              key={i}
              className={`max-w-3xl animate-fade-in whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                m.role === "user"
                  ? "ml-auto border border-white/10 bg-white/[0.08]"
                  : "border border-white/10 bg-surface text-body"
              }`}
            >
              {m.content}
            </div>
          ))}

          {Object.keys(nodeState).length > 0 && (
            <div className="max-w-3xl animate-scale-in space-y-4 rounded-2xl border border-white/10 bg-surface p-4">
              <div className="flex flex-wrap gap-3 text-sm">
                {Object.entries(NODE_LABELS).map(([node, label]) => {
                  const state = nodeState[node];
                  return (
                    <span
                      key={node}
                      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium transition ${
                        state === "done"
                          ? "border-teal/50 text-teal"
                          : state === "running"
                            ? "border-cta/50 text-cta"
                            : "border-white/10 text-muted"
                      }`}
                    >
                      <span
                        className={`inline-block h-1.5 w-1.5 rounded-full ${
                          state === "done"
                            ? "bg-teal"
                            : state === "running"
                              ? "bg-cta animate-pulse-dot"
                              : "bg-muted"
                        }`}
                      />
                      {label}
                    </span>
                  );
                })}
              </div>

              {streamError && (
                <p className="text-xs text-cta">{streamError}</p>
              )}

              {active?.planResult && (
                <>
                  <div className="flex gap-1 border-b border-white/10 pb-2">
                    {tabs.map((t) => (
                      <button
                        key={t.key}
                        onClick={() => setActiveTab(t.key)}
                        className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
                          activeTab === t.key
                            ? "bg-white/10 text-white"
                            : "text-muted hover:text-white"
                        }`}
                      >
                        {t.label}
                      </button>
                    ))}
                  </div>
                  <pre className="whitespace-pre-wrap font-body text-sm leading-relaxed text-body">
                    {active.planResult[activeTab] || ""}
                  </pre>
                </>
              )}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
          className="border-t border-white/10 p-4"
        >
          <div className="mx-auto flex max-w-3xl gap-3">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Describe your idea... type 'plan it' when ready"
              className="flex-1 rounded-md border border-white/10 bg-surface px-4 py-3 text-sm text-white outline-none transition placeholder:text-muted focus:border-cta/60"
            />
            <button
              type="submit"
              disabled={busy || !input.trim()}
              className="btn-primary !px-6"
            >
              {busy ? "Working" : "Send"}
            </button>
          </div>
        </form>
      </main>

      {showMemory && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 animate-fade-in">
          <div className="max-h-[70vh] w-full max-w-lg animate-scale-in overflow-y-auto rounded-2xl border border-white/10 bg-surface p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-medium tracking-tight">Memory</h2>
              <button
                onClick={() => setShowMemory(false)}
                className="btn-ghost"
                aria-label="Close"
              >
                Close
              </button>
            </div>
            {memories.length === 0 ? (
              <p className="text-sm text-muted">No saved memories yet.</p>
            ) : (
              <ul className="space-y-3">
                {memories.map((m, i) => (
                  <li
                    key={i}
                    className="whitespace-pre-wrap rounded-md border border-white/10 p-3 text-sm text-body"
                  >
                    {m}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
