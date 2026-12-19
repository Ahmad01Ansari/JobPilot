"use client";

import React, { useState } from "react";
import {
  ShieldCheck,
  Sparkles,
  Stethoscope,
  Image as ImageIcon,
  FileCheck2,
  Activity,
  Lock,
  Layers,
  ExternalLink,
  Mail,
  Copy,
  Check,
} from "lucide-react";

const FAYVION_PILLARS = [
  {
    icon: Activity,
    title: "Zero-Token Liveness Gate",
    tag: "PRE-FILTER",
    accent: "text-cyan-400 border-cyan-500/30 bg-cyan-500/10",
    description:
      "Detects closed, filled, or expired postings locally before spending LLM tokens or launching a browser apply run.",
  },
  {
    icon: FileCheck2,
    title: "Fact-Grounding Verification",
    tag: "ZERO HALLUCINATION",
    accent: "text-emerald-400 border-emerald-500/30 bg-emerald-500/10",
    description:
      "Every tailored pitch and answer is audited against your verified resume facts to block ungrounded metrics and leaked placeholders.",
  },
  {
    icon: ImageIcon,
    title: "Screenshot-to-Email Vision",
    tag: "MULTIMODAL",
    accent: "text-orange-400 border-orange-500/30 bg-orange-500/10",
    description:
      "Paste job-post screenshots directly into the AI Pilot to extract recruiter contacts, generate tailored outreach, and approve before sending.",
  },
  {
    icon: Stethoscope,
    title: "System Doctor & Auto-Update",
    tag: "CROSS-PLATFORM",
    accent: "text-violet-400 border-violet-500/30 bg-violet-500/10",
    description:
      "Built-in prerequisite diagnostics (--doctor) plus silent SHA-256 verified updates across Windows, macOS, and Linux.",
  },
];

export function FayvionAboutSection() {
  const [copied, setCopied] = useState(false);
  const CONTACT_EMAIL = "jobpilot@fayvionai.com";

  const handleCopyEmail = () => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      navigator.clipboard.writeText(CONTACT_EMAIL).catch(() => {});
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <section
      id="fayvion-ai"
      aria-labelledby="fayvion-ai-heading"
      className="py-20 border-t border-slate-800/80 bg-obsidian/75 backdrop-blur-[2px]"
    >
      <div className="mx-auto w-full max-w-[1560px] px-4 sm:px-8 lg:px-12">
        <div className="rounded-3xl border border-slate-800 bg-obsidian-surface/90 p-8 sm:p-10 lg:p-12 shadow-xl">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
            {/* Left: Fayvion AI Studio Identity */}
            <div className="lg:col-span-5 space-y-5">
              <div className="inline-flex items-center gap-2 text-xs font-medium text-orange-400">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Fayvion AI</span>
              </div>

              <h2
                id="fayvion-ai-heading"
                className="text-3xl sm:text-4xl font-bold tracking-tight text-white leading-[1.15]"
              >
                Built by <span className="text-orange-safety">Fayvion AI</span> for
                local-first career autonomy.
              </h2>

              <p className="text-base text-slate-300 leading-relaxed max-w-[56ch]">
                JobPilot is Fayvion AI&apos;s flagship desktop automation cockpit. Instead of
                uploading your resume and credentials to a cloud SaaS, everything runs
                natively on your machine with human-in-the-loop checkpoints and
                deterministic verification gates.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                <div className="rounded-xl border border-slate-800 bg-obsidian/90 p-3.5 flex items-center gap-3">
                  <Lock className="h-5 w-5 text-cyan-400 shrink-0" aria-hidden="true" />
                  <div>
                    <div className="text-xs font-mono font-semibold text-white">
                      100% Local Vault
                    </div>
                    <div className="text-[11px] text-slate-400">
                      SQLite WAL + OS Keychain
                    </div>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-obsidian/90 p-3.5 flex items-center gap-3">
                  <Layers className="h-5 w-5 text-orange-400 shrink-0" aria-hidden="true" />
                  <div>
                    <div className="text-xs font-mono font-semibold text-white">
                      10+ Portals &amp; ATS
                    </div>
                    <div className="text-[11px] text-slate-400">
                      v0.5.0 Release
                    </div>
                  </div>
                </div>
              </div>

              <div className="pt-2 flex flex-wrap items-center gap-3 text-xs font-mono text-slate-400">
                <span className="inline-flex items-center gap-1.5 text-emerald-400 w-full">
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                  Zero CAPTCHA bypass • Human-approved submissions
                </span>
                <a
                  href="https://fayvionai.com"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-obsidian px-3 py-1.5 text-xs font-mono text-slate-200 hover:border-orange-safety/60 hover:text-white transition-colors"
                >
                  <span>Visit fayvionai.com</span>
                  <ExternalLink className="h-3.5 w-3.5 text-orange-safety" aria-hidden="true" />
                </a>
                <div className="inline-flex items-center rounded-lg border border-slate-700 bg-obsidian overflow-hidden">
                  <a
                    href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("JobPilot Inquiry")}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono text-slate-200 hover:text-white hover:bg-slate-800/70 transition-colors"
                  >
                    <Mail className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                    <span>{CONTACT_EMAIL}</span>
                  </a>
                  <button
                    type="button"
                    onClick={handleCopyEmail}
                    aria-label="Copy contact email address"
                    title="Copy email address"
                    className="border-l border-slate-700 px-2.5 py-1.5 text-slate-400 hover:text-white hover:bg-slate-800/70 transition-colors cursor-pointer"
                  >
                    {copied ? (
                      <Check className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>
            </div>

            {/* Right: 4 Core v0.5.0 Capabilities */}
            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
              {FAYVION_PILLARS.map((item) => {
                const Icon = item.icon;
                return (
                  <article
                    key={item.title}
                    className="rounded-2xl border border-slate-800 bg-obsidian/80 p-5 flex flex-col justify-between gap-3 hover:border-slate-700 transition-colors duration-200"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between gap-2">
                        <div className="h-9 w-9 rounded-lg border border-slate-800 bg-slate-900 flex items-center justify-center text-slate-200">
                          <Icon className="h-4 w-4" aria-hidden="true" />
                        </div>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded-full border ${item.accent}`}
                        >
                          {item.tag}
                        </span>
                      </div>
                      <h3 className="text-base font-bold text-white tracking-tight">
                        {item.title}
                      </h3>
                      <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                        {item.description}
                      </p>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
