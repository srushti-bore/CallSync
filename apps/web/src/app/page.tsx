"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import gsap from "gsap";
import Lenis from "lenis";
import { ArrowRight, CheckCircle2, Lock, PhoneCall, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const CAPABILITIES = [
  {
    title: "Evidence-Linked AI Intelligence",
    body: "Every summary separates stated facts, extracted CRM fields, inferences, recommendations, and explicit insufficient-evidence disclosures.",
    icon: Sparkles,
    tone: "bg-[var(--brand-primary-soft)] text-[var(--claim-stated-text)]",
  },
  {
    title: "Multi-Tenant Governance",
    body: "Strict organization isolation, RBAC visibility scopes, legal holds, owner-approved support access grants, and append-only audit trails.",
    icon: Lock,
    tone: "bg-[var(--brand-blue-soft)] text-[var(--claim-extracted-text)]",
  },
  {
    title: "Android Import + Web Oversight",
    body: "Manual employee recording synchronization paired with review-first CRM follow-ups, pipeline stage governance, and truthful data-state analytics.",
    icon: PhoneCall,
    tone: "bg-[var(--brand-peach-soft)] text-[var(--claim-inferred-text)]",
  },
];

export default function LandingPage() {
  const prefersReduced = useReducedMotion();
  const heroRef = React.useRef<HTMLDivElement | null>(null);

  React.useEffect(() => {
    if (prefersReduced) return;

    const lenis = new Lenis({
      duration: 1.1,
      smoothWheel: true,
    });
    let rafId = 0;
    const raf = (time: number) => {
      lenis.raf(time);
      rafId = window.requestAnimationFrame(raf);
    };
    rafId = window.requestAnimationFrame(raf);

    const ctx = gsap.context(() => {
      gsap.from(".cs-hero-reveal", {
        y: 18,
        opacity: 0,
        duration: 0.55,
        stagger: 0.08,
        ease: "power2.out",
      });
    }, heroRef);

    return () => {
      ctx.revert();
      window.cancelAnimationFrame(rafId);
      lenis.destroy();
    };
  }, [prefersReduced]);

  return (
    <div ref={heroRef} className="min-h-screen bg-[var(--bg-app)]">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] bg-[var(--brand-primary)] text-sm font-bold text-[var(--text-on-brand)]">
            CS
          </span>
          <span className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
            CallSync
          </span>
        </div>
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="sm">
            <Link href="/sign-in">Sign in</Link>
          </Button>
          <Button asChild size="sm">
            <Link href="/register-organization">Create Workspace</Link>
          </Button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 pb-20 pt-10 sm:pt-16">
        <section className="relative overflow-hidden rounded-[var(--radius-xl)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-8 shadow-[var(--shadow-card)] sm:p-12">
          <div
            aria-hidden
            className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-[var(--brand-primary-soft)] blur-3xl opacity-70"
          />
          <div className="relative max-w-3xl space-y-5">
            <div className="cs-hero-reveal">
              <Badge variant="brand">Multi-Tenant CRM &amp; Call Intelligence</Badge>
            </div>
            <h1 className="cs-hero-reveal text-3xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-5xl">
              Customer conversations turned into verified CRM truth.
            </h1>
            <p className="cs-hero-reveal text-base leading-relaxed text-[var(--text-secondary)]">
              Built for management teams who demand auditable evidence links, honest
              coverage metrics, and strict human-in-the-loop review before CRM data changes.
            </p>
            <div className="cs-hero-reveal flex flex-wrap items-center gap-3 pt-2">
              <Button asChild size="lg">
                <Link href="/dashboard">
                  Open Web Workspace
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button asChild variant="secondary" size="lg">
                <Link href="/sign-in">Sign in with Work Email</Link>
              </Button>
            </div>
          </div>
        </section>

        <section className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
          {CAPABILITIES.map((cap, idx) => {
            const Icon = cap.icon;
            return (
              <motion.div
                key={cap.title}
                initial={prefersReduced ? false : { opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.35, delay: idx * 0.06 }}
              >
                <Card className="h-full">
                  <CardHeader>
                    <div
                      className={`mb-2 flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] ${cap.tone}`}
                    >
                      <Icon className="h-5 w-5" />
                    </div>
                    <CardTitle>{cap.title}</CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs leading-relaxed text-[var(--text-secondary)]">
                    {cap.body}
                  </CardContent>
                </Card>
              </motion.div>
            );
          })}
        </section>

        <section className="mt-10 flex flex-wrap items-center justify-between gap-4 rounded-[var(--radius-lg)] border border-[var(--border-subtle)] bg-[var(--brand-primary-tint)] px-6 py-5 text-xs text-[var(--text-secondary)]">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-4 w-4 text-[var(--claim-stated-text)]" />
            <span>
              HTTP-only cookie BFF sessions, tenant-isolated PostgreSQL scopes, and OpenAPI-typed contracts.
            </span>
          </div>
          <Link
            href="/register-organization"
            className="font-semibold text-[var(--claim-stated-text)] hover:underline"
          >
            Provision an organization →
          </Link>
        </section>
      </main>
    </div>
  );
}
