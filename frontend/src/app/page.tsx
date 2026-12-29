import Link from "next/link";
import Reveal from "@/components/reveal";

const FEATURES = [
  {
    n: "01",
    title: "Stress-tested assumptions",
    body: "Every plan starts with explicit assumptions — statement, risk, and how to validate each one.",
    orb: "#ff6b3e",
  },
  {
    n: "02",
    title: "Real phases & metrics",
    body: "3–5 phases with goals, deliverables, dependencies, timelines, and success metrics.",
    orb: "#2a9d9f",
  },
  {
    n: "03",
    title: "Honest costs",
    body: "One-time and monthly costs tagged [search] or [estimate] — never invented precise prices.",
    orb: "#fb923c",
  },
  {
    n: "04",
    title: "Edge cases first",
    body: "Minimum 6 risks scored by severity × likelihood, each with mitigation and trigger signals.",
    orb: "#e8590c",
  },
  {
    n: "05",
    title: "Live progress",
    body: "Watch planner, cost, edge-case, and PRD agents run with real streaming status.",
    orb: "#2a9d9f",
  },
  {
    n: "06",
    title: "Downloadable PRD",
    body: "A 9-section product requirements document as PDF or Markdown, ready to share.",
    orb: "#ff6b3e",
  },
];

const STEPS = [
  {
    n: "01",
    title: "Describe your idea",
    body: "Type a startup idea or paste context. The planner agent extracts goals, constraints, and open questions before anything is generated.",
    mock: "planner" as const,
  },
  {
    n: "02",
    title: "Agents stress-test in parallel",
    body: "Cost and edge-case agents see the real plan — pricing tagged honestly, risks scored by severity × likelihood.",
    mock: "agents" as const,
  },
  {
    n: "03",
    title: "Get a full PRD",
    body: "A 9-section document streams live and downloads as PDF or Markdown — assumptions, phases, costs, risks, non-goals.",
    mock: "prd" as const,
  },
];

const SHELVES = [
  {
    n: "01",
    title: "Assumptions",
    body: "Statement, risk, and validation path for every load-bearing belief in your idea.",
  },
  {
    n: "02",
    title: "Phases",
    body: "3–5 phases with goals, deliverables, dependencies, timelines, and success metrics.",
  },
  {
    n: "03",
    title: "Costs",
    body: "One-time and monthly breakdowns, free-tier path, 3-month total — every line tagged.",
  },
  {
    n: "04",
    title: "Risks",
    body: "Technical, adoption, cost blowout, legal, abuse, platform — scored and mitigated.",
  },
];

const STATS = [
  {
    value: "4",
    suffix: "",
    label: "Agents running live",
    note: "planner / cost / edge / doc",
  },
  {
    value: "9",
    suffix: "-section",
    label: "PRD document",
    note: "download PDF or Markdown",
  },
  {
    value: "6",
    suffix: "+",
    label: "Risks minimum",
    note: "scored severity x likelihood",
  },
  {
    value: "2",
    suffix: " min",
    label: "Typical plan time",
    note: "live streaming progress",
  },
];

const FAQ = [
  {
    q: "Is this a substitute for a business advisor?",
    a: "No. ProjectSmith is an ideation tool. Always validate AI-generated plans with qualified experts before acting.",
  },
  {
    q: "Where does the pricing data come from?",
    a: "Tavily Search results are tagged [search]; anything else is tagged [estimate]. When search is unavailable, all numbers are estimates.",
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

const TESTIMONIALS = [
  {
    quote:
      "Finally an ideation tool that tags estimates instead of inventing prices. The edge-case section alone saved us a pivot.",
    name: "Sara K.",
    role: "Founder, edtech",
  },
  {
    quote:
      "Live agent streaming makes the black box readable. I watched cost and risk agents argue with the plan in real time.",
    name: "Marcus T.",
    role: "Product lead",
  },
  {
    quote:
      "Downloaded the PRD, walked into a partner meeting, done. Feels like a junior strategist that never sleeps.",
    name: "Aisha R.",
    role: "Solo founder",
  },
  {
    quote:
      "The assumptions table is brutal in the best way. Every obvious step got a risk score and a validation task.",
    name: "Diego L.",
    role: "Startup advisor",
  },
];

function MockCard({ kind }: { kind: "planner" | "agents" | "prd" }) {
  if (kind === "planner") {
    return (
      <div className="group relative overflow-hidden rounded-2xl border border-white/10 bg-surface p-5 text-left hover-lift transition duration-300 hover:border-white/20 md:p-7">
        <div className="card-orb" style={{ background: "#ff6b3e" }} />
        <div className="relative">
          <div className="font-mono text-xs text-cta">planner</div>
          <div className="mt-3 space-y-2">
            <div className="h-2 w-3/4 rounded bg-white/20" />
            <div className="h-2 w-full rounded bg-white/10" />
            <div className="h-2 w-5/6 rounded bg-white/10" />
            <div className="mt-4 rounded-lg border border-white/10 px-3 py-2 text-xs text-body">
              assumption / risk / validation
            </div>
          </div>
        </div>
      </div>
    );
  }
  if (kind === "agents") {
    return (
      <div className="group relative overflow-hidden rounded-2xl border border-white/10 bg-surface p-5 text-left hover-lift transition duration-300 hover:border-white/20 md:p-7">
        <div className="card-orb" style={{ background: "#2a9d9f" }} />
        <div className="relative">
          <div className="flex flex-wrap gap-2">
            <span className="rounded-full border border-white/10 px-3 py-1 text-xs text-body">
              <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full bg-cta animate-pulse-dot align-middle" />
              cost running
            </span>
            <span className="rounded-full border border-white/10 px-3 py-1 text-xs text-body">
              <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full bg-teal animate-pulse-dot align-middle" />
              edge running
            </span>
          </div>
          <div className="mt-4 space-y-2">
            <div className="h-2 w-2/3 rounded bg-white/20" />
            <div className="h-2 w-full rounded bg-white/10" />
            <div className="rounded-lg border border-white/10 px-3 py-2 text-xs text-body">
              [search] / [estimate]
            </div>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div className="group relative overflow-hidden rounded-2xl border border-white/10 bg-surface p-5 text-left hover-lift transition duration-300 hover:border-white/20 md:p-7">
      <div className="card-orb" style={{ background: "#2a9d9f" }} />
      <div className="relative">
        <div className="font-mono text-xs text-cta">PRD</div>
        <div className="mt-3 space-y-1.5 text-xs text-body">
          <div>1 Summary</div>
          <div>2 Problem</div>
          <div>3 Assumptions</div>
          <div className="text-muted">6 more sections</div>
        </div>
        <div className="btn-primary mt-4 !px-3 !py-1.5 text-xs">
          Download PDF
        </div>
      </div>
    </div>
  );
}

export default function LandingPage() {
  return (
    <main className="bg-background text-foreground">
      <header
        className="sticky top-0 z-50 bg-background/90 backdrop-blur glass-effect border-b border-white/10"
      >
        <div
          className="relative mx-auto flex max-w-container items-center justify-between gap-6 px-6 py-3.5 md:px-8 lg:px-12"
        >
          <Link
            href="/"
            className="flex shrink-0 items-center gap-2 text-white no-underline hover-lift transition hover:opacity-90"
          >
            <span className="text-lg font-medium tracking-tight">
              ProjectSmith <span className="text-cta">AI</span>
            </span>
          </Link>
          <nav
            className="hidden flex-1 items-center justify-end gap-0.5 md:flex md:gap-1 lg:gap-2"
          >
            {[
              { href: "#how", label: "How it works" },
              { href: "#features", label: "Features" },
              { href: "#faq", label: "FAQ" },
            ].map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="relative rounded-md px-2 py-1.5 text-xs font-medium text-white no-underline hover-lift transition hover:text-cta md:px-3 md:text-sm"
              >
                {item.label}
                <span
                  className="absolute right-1 top-1/2 -translate-y-1/2 w-1 h-1 rounded-full bg-cta opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                ></span>
              </a>
            ))}
            <Link
              href="/login"
              className="btn-enhanced btn-primary px-4 py-2 text-xs lg:!px-5 lg:py-2.5 lg:!text-sm"
            >
              Get started
            </Link>
          </nav>
          <Link href="/login" className="btn-primary px-4 py-2 text-xs md:hidden">
            Get started
          </Link>
        </div>
      </header>

      <div className="relative overflow-x-hidden">
        <div
          className="pointer-events-none absolute left-1/2 top-[22%] z-0 h-[85vh] w-[min(160vw,2000px)] -translate-x-1/2 -translate-y-1/2 hero-glow"
        />

        <section className="relative z-10 pt-12 pb-16 lg:pt-20 lg:pb-24">
          <div className="mx-auto max-w-container px-6 lg:px-8">
            <div className="flex flex-col gap-8 lg:flex-row lg:items-center lg:gap-0">
              <Reveal
                className="reveal-enhanced from-left"
                style={{ animationDelay: "0ms" }}
              >
                <p className="mb-2 text-sm font-medium uppercase tracking-wider text-cta">
                  AI planning studio
                </p>
                <h1 className="mt-4 text-4xl font-bold uppercase leading-tight tracking-tight text-foreground md:text-5xl lg:text-6xl xl:text-7xl">
                  Startup plans,
                  <br />
                  validated
                </h1>
                <p className="mt-5 max-w-2xl text-base leading-relaxed text-body md:text-lg">
                  Stress-test assumptions, map phases and costs, surface edge
                  cases, and download a full PRD — with live agent progress as
                  it happens.
                </p>
              </Reveal>
              <div
                className="hidden h-24 w-px bg-white/10 lg:block"
                aria-hidden="true"
              />
              <Reveal
                delay={140}
                className="reveal-enhanced from-right"
              >
                <div className="flex flex-col gap-4 lg:w-1/3 lg:items-center lg:pl-8">
                  <Link
                    href="/login"
                    className="btn-enhanced btn-primary w-full"
                  >
                    Start planning
                  </Link>
                  <a
                    href="#how"
                    className="btn-secondary w-full"
                  >
                    See how it works
                  </a>
                </div>
              </Reveal>
            </div>
          </div>
        </section>

        <section
          id="features"
          className="relative z-10 border-t border-white/10 px-6 pt-10 pb-16 lg:px-8 lg:pt-14 lg:pb-24"
          aria-labelledby="features-heading"
        >
          <div className="mx-auto max-w-container">
            <Reveal>
              <p className="text-sm font-medium uppercase tracking-wider text-cta">
                In the product
              </p>
              <h2
                id="features-heading"
                className="mt-2 text-2xl font-medium text-foreground md:text-3xl lg:text-4xl"
              >
                Everything a validator needs
              </h2>
            </Reveal>
            <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map((f, i) => (
                <Reveal key={f.title} delay={(i % 3) * 80}>
                  <div
                    className="group relative h-full overflow-hidden rounded-2xl border border-white/10 bg-surface p-5 hover-lift transition duration-300 hover:-translate-y-1 hover:border-white/20 md:p-7"
                  >
                    <div className="card-orb" style={{ background: f.orb }} />
                    <div className="relative">
                      <span className="font-mono text-xs text-cta">{f.n}</span>
                      <h3 className="mt-3 text-xl font-medium text-foreground">
                        {f.title}
                      </h3>
                      <p className="mt-2 text-sm leading-relaxed text-body">
                        {f.body}
                      </p>
                    </div>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section
          id="how"
          className="relative z-10 border-t border-white/10 px-6 py-16 lg:px-8 lg:py-24"
          aria-labelledby="how-heading"
        >
          <div className="mx-auto max-w-container">
            <Reveal>
              <p className="text-sm font-medium uppercase tracking-wider text-cta">
                How it works
              </p>
              <h2
                id="how-heading"
                className="mt-2 text-2xl font-medium text-foreground md:text-3xl lg:text-4xl"
              >
                Three steps, one plan
              </h2>
            </Reveal>
            <div className="mt-12 space-y-12 lg:space-y-16">
              {STEPS.map((s, i) => (
                <Reveal key={s.n} delay={i * 60}>
                  <div
                    className={`grid items-center gap-8 lg:grid-cols-2 ${
                      i % 2 === 1 ? "lg:[&>*:first-child]:order-2" : ""
                    }`}
                  >
                    <div>
                      <span className="font-mono text-xs text-cta">{s.n}</span>
                      <h3 className="mt-3 text-xl font-medium text-foreground md:text-2xl">
                        {s.title}
                      </h3>
                      <p className="mt-3 max-w-xl text-sm leading-relaxed text-body md:text-base">
                        {s.body}
                      </p>
                    </div>
                    <MockCard kind={s.mock} />
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section
          className="relative z-10 border-t border-white/10 px-6 py-16 lg:px-8 lg:py-24"
          aria-labelledby="shelves-heading"
        >
          <div className="mx-auto max-w-container">
            <Reveal>
              <p className="text-sm font-medium uppercase tracking-wider text-cta">
                What you get
              </p>
              <h2
                id="shelves-heading"
                className="mt-2 text-2xl font-medium text-foreground md:text-3xl lg:text-4xl"
              >
                Four shelves, one PRD
              </h2>
            </Reveal>
            <div className="mt-10 grid gap-0 border-t border-white/10 md:grid-cols-2 lg:grid-cols-4">
              {SHELVES.map((s, i) => (
                <Reveal key={s.n} delay={i * 70}>
                  <div className="flex h-full flex-col border-b border-white/10 px-0 py-8 md:px-6 md:first:pl-0 md:last:pr-0 lg:border-b-0 lg:border-l lg:first:border-l-0">
                    <span className="font-mono text-xs text-cta">{s.n}</span>
                    <h3 className="mt-3 text-xl font-medium text-foreground">
                      {s.title}
                    </h3>
                    <p className="mt-2 flex-1 text-sm leading-relaxed text-body">
                      {s.body}
                    </p>
                    <ul className="mt-6 flex flex-wrap gap-2">
                      <li>
                        <Link
                          href="/login"
                          className="inline-flex items-center gap-1 rounded-full border border-white/10 px-3 py-1 text-xs text-foreground transition hover:border-cta hover:text-cta"
                        >
                          Start
                        </Link>
                      </li>
                    </ul>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section
          className="relative z-10 bg-background px-6 py-10 lg:px-8 lg:py-14"
          aria-labelledby="stats-heading"
        >
          <div className="mx-auto max-w-container">
            <Reveal>
              <div className="max-w-2xl">
                <p className="text-sm font-medium uppercase tracking-wider text-cta">
                  By the numbers
                </p>
                <h2
                  id="stats-heading"
                  className="mt-2 text-2xl font-medium text-foreground md:text-3xl lg:text-4xl"
                >
                  Built for speed and honesty
                </h2>
              </div>
            </Reveal>
            <Reveal delay={80}>
              <dl className="mt-10 grid grid-cols-2 overflow-hidden rounded-2xl border border-white/10 lg:grid-cols-4">
                {STATS.map((s, i) => (
                  <div
                    key={s.label}
                    className={`p-6 transition hover:bg-white/[0.03] md:p-8 ${
                      i % 2 === 1 ? "border-l border-white/10" : ""
                    } ${
                      i >= 2 ? "border-t border-white/10 lg:border-t-0" : ""
                    } ${i > 0 ? "lg:border-l lg:border-white/10" : ""}`}
                  >
                    <dd className="text-4xl font-medium tracking-tight text-foreground md:text-5xl">
                      {s.value}
                      <span className="text-cta">{s.suffix}</span>
                    </dd>
                    <dt className="mt-3 text-sm font-medium text-foreground">
                      {s.label}
                    </dt>
                    <p className="mt-1 text-xs text-muted">{s.note}</p>
                  </div>
                ))}
              </dl>
            </Reveal>
          </div>
        </section>

        <section className="relative z-10 overflow-hidden border-t border-white/10 py-16">
          <div className="mx-auto max-w-container px-6 lg:px-8">
            <Reveal>
              <p className="text-sm font-medium uppercase tracking-wider text-cta">
                Early users
              </p>
              <h2 className="mt-2 text-2xl font-medium text-foreground md:text-3xl">
                Built for people who ship
              </h2>
            </Reveal>
          </div>
          <div className="mt-10 flex w-max gap-6 animate-marquee px-6">
            {[...TESTIMONIALS, ...TESTIMONIALS].map((t, i) => (
              <figure
                key={i}
                className="relative w-80 shrink-0 overflow-hidden rounded-2xl border border-white/10 bg-surface p-5 text-left hover-lift transition duration-300 hover:border-white/20 md:p-7"
              >
                <blockquote className="text-sm leading-relaxed text-body">
                  &ldquo;{t.quote}&rdquo;
                </blockquote>
                <figcaption className="mt-4 text-sm">
                  <span className="font-medium text-white">{t.name}</span>
                  <span className="text-muted"> / {t.role}</span>
                </figcaption>
              </figure>
            ))}
          </div>
        </section>

        <section
          className="relative z-10 bg-background px-6 py-10 lg:px-8 lg:py-14"
          aria-labelledby="lab-heading"
        >
          <div className="mx-auto max-w-container">
            <Reveal>
              <div className="rounded-2xl border border-white/10 bg-dashboard-card px-8 py-16 text-center transition duration-300 hover:border-cta/30 md:px-12 lg:px-20">
                <p className="text-sm font-medium uppercase tracking-wider text-cta">
                  ProjectSmith Lab
                </p>
                <h2
                  id="lab-heading"
                  className="mx-auto mt-4 max-w-3xl text-3xl font-medium tracking-tight text-foreground md:text-4xl lg:text-5xl"
                >
                  Ideas die in decks. Plans survive contact with reality.
                </h2>
                <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-body md:text-lg">
                  Every assumption gets a risk score. Every cost gets a tag.
                  Every phase gets a success metric — before you spend a taka.
                </p>
                <Link href="/login" className="btn-pill mt-10">
                  Validate your idea
                </Link>
              </div>
            </Reveal>
          </div>
        </section>

        <section
          id="faq"
          className="relative z-10 border-t border-white/10 px-6 py-16 lg:px-8 lg:py-24"
          aria-labelledby="faq-heading"
        >
          <div className="mx-auto max-w-3xl">
            <Reveal>
              <h2
                id="faq-heading"
                className="text-center text-3xl font-medium tracking-tight text-foreground md:text-4xl lg:text-5xl"
              >
                Frequently Asked Questions
              </h2>
            </Reveal>
            <div className="mt-12 flex flex-col">
              {FAQ.map((item, i) => (
                <Reveal key={item.q} delay={i * 50}>
                  <details className="group border-b border-white/10">
                    <summary className="flex w-full cursor-pointer list-none items-center justify-between px-4 py-4 text-left text-sm font-medium text-foreground transition hover:bg-white/5">
                      {item.q}
                      <svg
                        className="h-5 w-5 shrink-0 transition-transform duration-200 group-open:rotate-180"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                      >
                        <path d="M6 9l6 6 6-6" />
                      </svg>
                    </summary>
                    <div className="px-4 pb-4 text-sm text-body animate-fade-in">
                      <p className="leading-relaxed">{item.a}</p>
                    </div>
                  </details>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section
          className="relative z-10 bg-background px-6 py-10 lg:px-8 lg:py-14"
          aria-labelledby="cta-heading"
        >
          <div className="mx-auto max-w-2xl text-center">
            <Reveal>
              <h2
                id="cta-heading"
                className="text-3xl font-medium tracking-tight text-foreground md:text-4xl lg:text-5xl"
              >
                Less guessing starts with one plan.
              </h2>
              <p className="mt-4 text-body">
                Bring an idea. Leave with assumptions, phases, costs, risks, and
                a PRD you can share.
              </p>
              <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
                <Link href="/login" className="btn-primary">
                  Start planning
                </Link>
                <a href="#features" className="btn-secondary">
                  Explore features
                </a>
              </div>
            </Reveal>
          </div>
        </section>
      </div>

      <footer className="border-t border-white/10 bg-background">
        <div className="mx-auto grid max-w-container gap-10 px-6 py-14 md:grid-cols-3 lg:px-8">
          <div>
            <div className="text-lg font-medium tracking-tight">
              ProjectSmith <span className="text-cta">AI</span>
            </div>
            <p className="mt-3 max-w-xs text-sm text-body">
              AI ideation tool — not legal or financial advice.
            </p>
          </div>
          <div className="text-sm">
            <div className="font-medium text-foreground">Product</div>
            <ul className="mt-3 space-y-2 text-body">
              <li>
                <a href="#features" className="transition hover:text-cta">
                  Features
                </a>
              </li>
              <li>
                <a href="#how" className="transition hover:text-cta">
                  How it works
                </a>
              </li>
              <li>
                <Link href="/login" className="transition hover:text-cta">
                  Get started
                </Link>
              </li>
            </ul>
          </div>
          <div className="text-sm">
            <div className="font-medium text-foreground">Resources</div>
            <ul className="mt-3 space-y-2 text-body">
              <li>
                <a href="#faq" className="transition hover:text-cta">
                  FAQ
                </a>
              </li>
            </ul>
          </div>
        </div>
        <div className="border-t border-white/10">
          <div className="mx-auto max-w-container px-6 py-5 text-center text-xs text-muted lg:px-8">
            ProjectSmith AI / Copyright 2026
          </div>
        </div>
      </footer>
    </main>
  );
}