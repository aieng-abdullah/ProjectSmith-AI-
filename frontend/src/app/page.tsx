import Link from "next/link";

const FEATURES = [
  {
    title: "Stress-tested assumptions",
    body: "Every plan starts with explicit assumptions — statement, risk, and how to validate each one.",
  },
  {
    title: "Real phases & metrics",
    body: "3–5 phases with goals, deliverables, dependencies, timelines, and success metrics.",
  },
  {
    title: "Honest costs",
    body: "One-time and monthly costs tagged [search] or [estimate] — never invented precise prices.",
  },
  {
    title: "Edge cases first",
    body: "Minimum 6 risks scored by severity × likelihood, each with mitigation and trigger signals.",
  },
  {
    title: "Live progress",
    body: "Watch planner, cost, edge-case, and PRD agents run with real streaming status.",
  },
  {
    title: "Downloadable PRD",
    body: "A 9-section product requirements document as PDF or Markdown, ready to share.",
  },
];

const FAQ = [
  {
    q: "Is this a substitute for a business advisor?",
    a: "No. ProjectSmith is an ideation tool. Always validate AI-generated plans with qualified experts before acting.",
  },
  {
    q: "Where does the pricing data come from?",
    a: "Brave Search results are tagged [search]; anything else is tagged [estimate]. When search is unavailable, all numbers are estimates.",
  },
  {
    q: "What do I get at the end?",
    a: "A full plan, cost breakdown, edge-case analysis, and a 9-section PRD — streamable live and downloadable as PDF or Markdown.",
  },
  {
    q: "Is my data private?",
    a: "Sessions are tied to your Google account. Long-term memory is stored per-user and can be cleared from the sidebar.",
  },
];

export default function LandingPage() {
  return (
    <main className="bg-ink text-white">
      <header className="sticky top-0 z-50 border-b border-hairline bg-ink/80 backdrop-blur">
        <div className="mx-auto max-w-6xl flex items-center justify-between px-6 py-4">
          <span className="text-xl">
            ProjectSmith{" "}
            <span className="accent-gradient text-transparent bg-clip-text">AI</span>
          </span>
          <nav className="flex items-center gap-6 text-sm text-white/70">
            <a href="#features" className="hover:text-white">Features</a>
            <a href="#faq" className="hover:text-white">FAQ</a>
            <Link
              href="/login"
              className="rounded-full accent-gradient px-4 py-2 font-medium text-white"
            >
              Get started
            </Link>
          </nav>
        </div>
      </header>

      <section className="hero-glow">
        <div className="mx-auto max-w-4xl px-6 pt-24 pb-20 text-center">
          <h1 className="text-5xl md:text-6xl leading-tight">
            Turn a startup idea into a{" "}
            <span className="accent-gradient text-transparent bg-clip-text">
              validated plan
            </span>
          </h1>
          <p className="mt-6 text-lg text-white/60 max-w-2xl mx-auto">
            Stress-test assumptions, map phases and costs, surface edge cases,
            and download a full PRD — with live agent progress as it happens.
          </p>
          <div className="mt-10 flex justify-center gap-4">
            <Link
              href="/login"
              className="rounded-2xl accent-gradient px-8 py-3.5 font-medium"
            >
              Start planning — it&apos;s free
            </Link>
            <a
              href="#features"
              className="rounded-2xl border border-hairline px-8 py-3.5 text-white/80 hover:bg-white/5"
            >
              See how it works
            </a>
          </div>
        </div>
      </section>

      <section id="features" className="border-t border-hairline">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <h2 className="text-3xl text-center">Everything a validator needs</h2>
          <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div
                key={f.title}
                className="rounded-2xl border border-hairline bg-surface p-6"
              >
                <h3 className="text-xl">{f.title}</h3>
                <p className="mt-3 text-sm text-white/60 leading-relaxed">
                  {f.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="faq" className="border-t border-hairline">
        <div className="mx-auto max-w-3xl px-6 py-20">
          <h2 className="text-3xl text-center">FAQ</h2>
          <div className="mt-10 space-y-6">
            {FAQ.map((item) => (
              <details
                key={item.q}
                className="rounded-2xl border border-hairline bg-surface px-6 py-4 group"
              >
                <summary className="cursor-pointer font-medium list-none flex justify-between items-center">
                  {item.q}
                  <span className="text-accent group-open:rotate-45 transition">+</span>
                </summary>
                <p className="mt-3 text-sm text-white/60 leading-relaxed">
                  {item.a}
                </p>
              </details>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-hairline">
        <div className="mx-auto max-w-6xl px-6 py-10 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-white/50">
          <span>
            ProjectSmith AI — AI ideation tool, not legal or financial advice.
          </span>
          <div className="flex gap-6">
            <Link href="/login" className="hover:text-white">Get started</Link>
            <a href="#features" className="hover:text-white">Features</a>
          </div>
        </div>
      </footer>
    </main>
  );
}
