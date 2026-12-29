"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import dynamic from "next/dynamic";
import { createClient } from "@/lib/supabase/client";
import { apiFetch, type PlanResult } from "@/lib/api";
import { streamChat, streamPlan, type StreamEvent } from "@/lib/stream";
import { Markdown } from "@/components/markdown";

const ChatScene = dynamic(() => import("@/components/chat-scene"), {
  ssr: false,
});

const SUGGESTIONS = [
  "SaaS invoicing tool for freelancers",
  "Marketplace for local artisans",
  "AI resume coach for junior devs",
];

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

function isTransientError(content: string): boolean {
  return (
    content.startsWith("Error:") ||
    content.includes("[Error: Model response interrupted.]") ||
    content.includes("[Error: Missing state key")
  );
}

function sanitizeThreads(parsed: Thread[]): Thread[] {
  const cleaned = parsed.map((t) => ({
    ...t,
    messages: t.messages.filter(
      (m) => m.content.trim() !== "" && !isTransientError(m.content)
    ),
  }));
  let sawEmptyDefault = false;
  return cleaned.filter((t) => {
    const emptyDefault =
      t.messages.length === 0 &&
      !t.planResult &&
      t.title === "New project";
    if (emptyDefault) {
      if (sawEmptyDefault) return false;
      sawEmptyDefault = true;
    }
    return true;
  });
}

function buildConversation(messages: ChatMsg[], excludeLast = true): string {
  const list = excludeLast ? messages.slice(0, -1) : messages;
  return list
    .map(
      (m) => `${m.role === "user" ? "User" : "ProjectSmith"}: ${m.content}`
    )
    .join("\n");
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
  const inputRef = useRef<HTMLInputElement>(null);

  const active = threads.find((t) => t.id === activeId) ?? null;

  useEffect(() => {
    const raw = localStorage.getItem(storageKey(email));
    if (raw) {
      try {
        const parsed = JSON.parse(raw) as Thread[];
        const sanitized = sanitizeThreads(parsed);
        setThreads(sanitized);
        localStorage.setItem(storageKey(email), JSON.stringify(sanitized));
        if (sanitized.length > 0) setActiveId(sanitized[0].id);
        else {
          const t = newThread();
          setThreads([t]);
          setActiveId(t.id);
        }
      } catch {
        const t = newThread();
        setThreads([t]);
        setActiveId(t.id);
      }
    } else {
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
    const current = threads.find((t) => t.id === activeId);
    if (
      current &&
      current.messages.length === 0 &&
      !current.planResult &&
      current.title === "New project"
    ) {
      setNodeState({});
      setStreamError(null);
      return;
    }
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

  function removeTrailingAssistant(threadId: string) {
    setThreads((prev) => {
      const next = prev.map((t) => {
        if (t.id !== threadId) return t;
        const msgs = [...t.messages];
        if (
          msgs.length > 0 &&
          msgs[msgs.length - 1].role === "assistant" &&
          msgs[msgs.length - 1].content.trim() === ""
        ) {
          msgs.pop();
        }
        return { ...t, messages: msgs };
      });
      localStorage.setItem(storageKey(email), JSON.stringify(next));
      return next;
    });
  }

  async function send() {
    const message = input.trim();
    if (!message || busy || !active) return;
    setInput("");
    setBusy(true);
    setStreamError(null);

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
        const context = buildConversation(withUser.messages, false);
        await runPlan(context, withUser);
      } else {
        const msgIndex = withUser.messages.length;
        const conversation = buildConversation(withUser.messages, true);
        let acc = "";
        let gotDone = false;

        const setAssistant = (content: string) => {
          setThreads((prev) => {
            const next = prev.map((t) =>
              t.id === activeId
                ? {
                    ...t,
                    messages: t.messages.map((m, i) =>
                      i === msgIndex ? { ...m, content } : m
                    ),
                  }
                : t
            );
            localStorage.setItem(storageKey(email), JSON.stringify(next));
            return next;
          });
        };

        setThreads((prev) => {
          const next = prev.map((t) =>
            t.id === activeId
              ? {
                  ...t,
                  messages: [
                    ...t.messages,
                    { role: "assistant" as const, content: "" },
                  ],
                }
              : t
          );
          localStorage.setItem(storageKey(email), JSON.stringify(next));
          return next;
        });

        try {
          await streamChat(
            { thread_id: withUser.id, message, conversation },
            (ev: StreamEvent) => {
              if (ev.node !== "chat") return;
              if (ev.status === "delta") {
                acc += String(ev.data?.text ?? "");
                setAssistant(acc);
              } else if (ev.status === "done") {
                gotDone = true;
                const full = String(ev.data?.text ?? acc);
                acc = full || acc;
                setAssistant(acc);
              }
            }
          );
        } catch {
          const resp = await apiFetch("/chat", {
            method: "POST",
            body: JSON.stringify({
              thread_id: withUser.id,
              message,
              conversation,
            }),
          });
          if (!resp.ok) {
            if (resp.status === 401) {
              throw new Error("Session expired — log in again.");
            }
            if (resp.status === 429) {
              throw new Error("Too many messages — wait a minute and retry.");
            }
            throw new Error(`chat failed (${resp.status})`);
          }
          const body = (await resp.json()) as { response: string };
          acc = body.response;
          setAssistant(acc);
        }

        if (isTransientError(acc)) {
          throw new Error(
            acc.includes("[Error: Model response interrupted.]")
              ? "Model response interrupted — try again."
              : acc.replace(/^Error:\s*/, "")
          );
        }
        if (!gotDone && !acc) {
          throw new Error("empty chat response");
        }
      }
    } catch (err) {
      const text =
        err instanceof Error ? err.message : "Unexpected error talking to backend.";
      removeTrailingAssistant(withUser.id);
      setStreamError(text);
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
    <div className="flex h-screen text-foreground">
      <div className="scene-layer">
        <ChatScene className="scene-canvas" />
      </div>

      <aside className="flex w-72 shrink-0 flex-col border-r border-white/10 bg-surface/70 backdrop-blur-sm">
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
              className={`thread-item w-full truncate rounded-md border border-transparent px-3 py-2 text-left text-sm ${
                t.id === activeId
                  ? "active"
                  : "text-body hover:bg-white/[0.04] hover:text-white"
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

        <div className="chat-scroll flex-1 space-y-4 overflow-y-auto px-6 py-4">
          {active && active.messages.length === 0 && !busy && (
            <div className="flex h-full flex-col items-center justify-center gap-7 text-center animate-fade-in">
              <div className="glass-effect rounded-2xl border border-white/10 bg-background/70 px-8 py-7">
                <p className="text-sm font-medium uppercase tracking-wider text-cta">
                  ProjectSmith Lab
                </p>
                <h2 className="mt-3 text-2xl font-medium tracking-tight text-foreground md:text-3xl">
                  Describe your idea. Stress-test it.
                </h2>
                <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-body">
                  Type anything below — or pick a starter. When ready, type
                  &ldquo;plan it&rdquo; to run the planner, cost, edge-case and
                  PRD agents live.
                </p>
                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => {
                        setInput(s);
                        inputRef.current?.focus();
                      }}
                      className="rounded-full border border-white/10 px-4 py-2 text-xs text-body transition hover:border-cta hover:text-cta md:text-sm"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {active?.messages.map((m, i) => (
            <div
              key={i}
              className={`msg-bubble animate-fade-in max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                m.role === "user"
                  ? "msg-user ml-auto whitespace-pre-wrap"
                  : "msg-assistant"
              }`}
            >
              {m.role === "user" ? m.content : <Markdown text={m.content} />}
            </div>
          ))}

          {streamError && (
            <div className="msg-error msg-bubble max-w-3xl whitespace-pre-wrap rounded-2xl border px-4 py-3 text-sm leading-relaxed">
              {streamError}
            </div>
          )}

          {busy && (
            <div className="msg-assistant msg-bubble animate-scale-in inline-flex max-w-3xl items-center gap-2 rounded-2xl px-4 py-3">
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-cta" />
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-cta" />
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-cta" />
              <span className="ml-1 text-xs text-muted">ProjectSmith is thinking</span>
            </div>
          )}

          {Object.keys(nodeState).length > 0 && (
            <div className="plan-panel animate-scale-in max-w-3xl space-y-4 rounded-2xl border border-white/10 bg-surface p-4">
              <div className="flex flex-wrap gap-3 text-sm">
                {Object.entries(NODE_LABELS).map(([node, label]) => {
                  const state = nodeState[node];
                  return (
                    <span
                      key={node}
                      className={`node-chip inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${
                        state === "done"
                          ? "border-teal/50 bg-teal/10 text-teal"
                          : state === "running"
                            ? "border-cta/50 bg-cta/10 text-cta"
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

              {active?.planResult && (
                <>
                  <div className="flex gap-1 border-b border-white/10 pb-2">
                    {tabs.map((t) => (
                      <button
                        key={t.key}
                        onClick={() => setActiveTab(t.key)}
                        className={`tab-pill rounded-md px-3 py-1.5 text-sm font-medium ${
                          activeTab === t.key
                            ? "bg-white/10 text-white"
                            : "text-muted"
                        }`}
                      >
                        {t.label}
                      </button>
                    ))}
                  </div>
                  <div className="text-sm leading-relaxed text-body">
                    <Markdown text={active.planResult[activeTab] || ""} />
                  </div>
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
          <div className="input-shell mx-auto flex max-w-3xl gap-3 rounded-xl border border-white/10 bg-surface px-3 py-2">
            <input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Describe your idea... type 'plan it' when ready"
              className="min-w-0 flex-1 bg-transparent px-2 py-2.5 text-sm text-white outline-none placeholder:text-muted"
            />
            <button
              type="submit"
              disabled={busy || !input.trim()}
              className="btn-primary !px-5 !py-2.5"
            >
              {busy ? (
                <span className="inline-flex items-center gap-1.5">
                  <span className="typing-dot h-1.5 w-1.5 rounded-full bg-white" />
                  <span className="typing-dot h-1.5 w-1.5 rounded-full bg-white" />
                  <span className="typing-dot h-1.5 w-1.5 rounded-full bg-white" />
                </span>
              ) : (
                "Send"
              )}
            </button>
          </div>
        </form>
      </main>

      {showMemory && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 animate-fade-in backdrop-blur-sm">
          <div className="max-h-[70vh] w-full max-w-lg animate-scale-in overflow-y-auto rounded-2xl border border-white/10 bg-surface p-6 shadow-2xl">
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
                    className="whitespace-pre-wrap rounded-md border border-white/10 p-3 text-sm text-body transition hover:border-cta/40 hover:bg-white/[0.03]"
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
