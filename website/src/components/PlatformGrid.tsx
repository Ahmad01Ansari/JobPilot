"use client";

import React, { useState } from "react";
import Image from "next/image";
import { Globe, Shield, Cpu, ExternalLink, ArrowRight, Layers, Sparkles } from "lucide-react";

const PORTAL_ICON_IDS = new Set([
  "linkedin",
  "naukri",
  "indeed",
  "glassdoor",
  "foundit",
  "instahyre",
  "wellfound",
  "hirist",
  "internshala",
  "unstop",
]);

function PlatformBrandIcon({ id, name, brandColor }: { id: string; name: string; brandColor: string }) {
  if (PORTAL_ICON_IDS.has(id)) {
    return (
      <div
        className="h-9 w-9 rounded-lg border border-slate-700/80 bg-white/95 flex items-center justify-center p-1.5 shrink-0 shadow-sm"
        style={{ boxShadow: `0 0 12px ${brandColor}28` }}
      >
        <Image
          src={`/platform_icons/${id}.png`}
          alt={`${name} icon`}
          width={24}
          height={24}
          className="h-6 w-6 object-contain"
        />
      </div>
    );
  }

  return (
    <div
      className="h-9 w-9 rounded-lg border flex items-center justify-center shrink-0 shadow-sm"
      style={{
        borderColor: `${brandColor}50`,
        backgroundColor: `${brandColor}18`,
        color: brandColor,
      }}
      aria-hidden="true"
    >
      {id === "greenhouse" && (
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.1">
          <path d="M12 3c4.5 3.2 6.5 7 6.5 11a6.5 6.5 0 1 1-13 0c0-4 2-7.8 6.5-11Z" />
          <path d="M12 10v10" />
        </svg>
      )}
      {id === "lever" && (
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M7 5v14h10" />
          <circle cx="15" cy="9" r="2.2" />
        </svg>
      )}
      {id === "workday" && (
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 9a7 7 0 0 1 14 0" />
          <path d="M4 13l3 6 5-4 5 4 3-6" />
        </svg>
      )}
      {id === "ashby" && (
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 4 4.5 20h3.3l1.7-3.8h5L16.2 20h3.3L12 4Z" />
          <path d="M10.4 13h3.2" />
        </svg>
      )}
    </div>
  );
}

interface PlatformItem {
  id: string;
  name: string;
  brandColor: string;
  badge: "Verified Operational" | "Beta Integration";
  badgeType: "verified" | "beta";
  summary: string;
  metrics: string;
  capabilities: string[];
}

const JOB_PORTALS: PlatformItem[] = [
  {
    id: "linkedin",
    name: "LinkedIn",
    brandColor: "#0a66c2",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Automated search, Easy Apply workflow, job status parsing, and rate-limited submission.",
    metrics: "Easy Apply • Cookie Session",
    capabilities: ["Pre-flight safety gate", "Rate-limit pacing", "Status tracker"],
  },
  {
    id: "naukri",
    name: "Naukri",
    brandColor: "#0078db",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Multi-parameter job search, direct apply flow, questionnaire mapping, and quota monitoring.",
    metrics: "Direct Apply • Daily Quota",
    capabilities: ["Questionnaire resolver", "Quota monitor", "Diagnostic logging"],
  },
  {
    id: "indeed",
    name: "Indeed",
    brandColor: "#2164f4",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Intelligent job discovery, form analyzer, multi-step application handling, and checkpoint pauses.",
    metrics: "Multi-Step • Form Analyzer",
    capabilities: ["Input classifier", "Pagination recovery", "Resume injector"],
  },
  {
    id: "glassdoor",
    name: "Glassdoor",
    brandColor: "#0caa41",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Discovery and application detection engine with integrated modal recovery and review parsing.",
    metrics: "Modal Recovery • Safe Submit",
    capabilities: ["Popup manager", "Page classifier", "Safe submission"],
  },
  {
    id: "foundit",
    name: "Foundit (Monster)",
    brandColor: "#8b5cf6",
    badge: "Beta Integration",
    badgeType: "beta",
    summary: "Job discovery and apply adapter currently undergoing community testing and calibration.",
    metrics: "Search Parser • Session Sync",
    capabilities: ["Session checker", "Search parser", "Continuous calibration"],
  },
  {
    id: "instahyre",
    name: "InstaHyre",
    brandColor: "#14b8a6",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Automated profile sync, curated tech-role discovery, and one-click application submission.",
    metrics: "Profile Sync • Curated Feed",
    capabilities: ["Profile sync", "Skill matching", "Rate-safe apply"],
  },
  {
    id: "wellfound",
    name: "Wellfound (AngelList)",
    brandColor: "#ec4899",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Startup job discovery, equity/salary filtering, and direct founder-note application workflows.",
    metrics: "Startup Roles • Founder Notes",
    capabilities: ["Startup filters", "Pitch note injection", "Profile sync"],
  },
  {
    id: "hirist",
    name: "Hirist",
    brandColor: "#38bdf8",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Tech-focused role filtering, skill tag alignment, and automated application tracking.",
    metrics: "Tech Stack • Fast Apply",
    capabilities: ["Tech stack tags", "Profile sync", "Status audit"],
  },
  {
    id: "internshala",
    name: "Internshala",
    brandColor: "#06b6d4",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Structured internship and early-career automation with screening question resolution.",
    metrics: "Early Career • Q&A Grounded",
    capabilities: ["Screening Q&A", "Resume sync", "Duplicate guard"],
  },
  {
    id: "unstop",
    name: "Unstop",
    brandColor: "#f97316",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Campus, hackathon, and early-career job discovery paired with profile synchronization.",
    metrics: "Opportunities • Profile Sync",
    capabilities: ["Role discovery", "Profile sync", "Audit trail"],
  },
];

const ENTERPRISE_ATS: PlatformItem[] = [
  {
    id: "greenhouse",
    name: "Greenhouse",
    brandColor: "#00b171",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Universal Agent parses standard Greenhouse candidate forms, custom screening questions, and uploads.",
    metrics: "Universal State Machine",
    capabilities: ["Field-to-fact mapping", "Multi-questionnaire support", "Cover letter injection"],
  },
  {
    id: "lever",
    name: "Lever",
    brandColor: "#f26522",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Seamless single-page and multi-page application processing with automatic resume parsing detection.",
    metrics: "Single-Page Fast Apply",
    capabilities: ["Custom questions", "Instant parsing check", "Deterministic input match"],
  },
  {
    id: "workday",
    name: "Workday",
    brandColor: "#f58220",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Multi-stage enterprise application tracking with iframe navigation and account-session retention.",
    metrics: "Iframe Boundary Resolver",
    capabilities: ["Multi-stage step navigation", "Cross-origin frame traversal", "Field validation recovery"],
  },
  {
    id: "ashby",
    name: "Ashby",
    brandColor: "#6366f1",
    badge: "Verified Operational",
    badgeType: "verified",
    summary: "Modern ATS form analyzer handling nested inputs, reactive schemas, and interactive validation.",
    metrics: "Reactive Form Engine",
    capabilities: ["Dynamic input detection", "Interactive validation", "Instant submission audit"],
  },
];

function PlatformCard({ item }: { item: PlatformItem }) {
  const [isHovered, setIsHovered] = useState(false);

  return (
    <div
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      className="relative rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6 transition-all duration-300 flex flex-col justify-between overflow-hidden backdrop-blur-md hover:border-slate-700 hover:bg-slate-900 shadow-lg group h-full min-h-[265px]"
      style={{
        boxShadow: isHovered ? `0 0 25px ${item.brandColor}18` : undefined,
        borderColor: isHovered ? `${item.brandColor}60` : undefined,
      }}
    >
      {/* Brand Ambient Glow Sheen */}
      <div
        className="absolute inset-0 pointer-events-none transition-opacity duration-300"
        style={{
          opacity: isHovered ? 0.08 : 0,
          background: `radial-gradient(ellipse at top right, ${item.brandColor}, transparent 70%)`,
        }}
      />

      {/* Top Header: Real Platform Icon + Full Name */}
      <div className="flex-1 flex flex-col">
        <div className="flex items-center gap-3 pb-3 border-b border-slate-800/80">
          <PlatformBrandIcon id={item.id} name={item.name} brandColor={item.brandColor} />
          <h3 className="font-bold text-white text-base sm:text-[17px] tracking-tight group-hover:text-slate-100 transition-colors leading-snug">
            {item.name}
          </h3>
        </div>

        {/* Core Summary */}
        <p className="mt-3.5 text-xs sm:text-sm text-slate-300 leading-relaxed font-normal flex-1">
          {item.summary}
        </p>

        {/* Feature Capabilities Pills */}
        <div className="mt-4 flex flex-wrap gap-1.5">
          {item.capabilities.map((cap, i) => (
            <span
              key={i}
              className="text-[10px] font-mono px-2 py-0.5 rounded-md border border-slate-800 bg-slate-950/70 text-slate-400 group-hover:text-slate-300 group-hover:border-slate-700 transition-colors"
            >
              {cap}
            </span>
          ))}
        </div>
      </div>

      {/* Bottom Telemetry Metric */}
      <div className="mt-5 pt-3 border-t border-slate-800/60 flex items-center justify-between gap-2 text-[11px] font-mono text-slate-400 min-w-0">
        <span className="flex items-center gap-1.5 text-slate-400 min-w-0 truncate">
          <Cpu className="h-3.5 w-3.5 text-slate-500 shrink-0" />
          <span className="truncate">{item.metrics}</span>
        </span>
        <span
          className="shrink-0 text-[10px] font-mono font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full border whitespace-nowrap"
          style={{
            borderColor: `${item.brandColor}50`,
            color: item.brandColor,
            backgroundColor: `${item.brandColor}15`,
          }}
        >
          Ready
        </span>
      </div>
    </div>
  );
}

export function PlatformGrid() {
  const [activeTab, setActiveTab] = useState<"all" | "portals" | "ats">("all");

  return (
    <section id="platforms" className="py-20 border-t border-slate-800/80 bg-slate-950/70 relative overflow-hidden">
      {/* Background Accent Grid */}
      <div className="absolute inset-0 pointer-events-none opacity-[0.025] bg-[radial-gradient(#ffffff_1px,transparent_1px)] [background-size:24px_24px]" />

      <div className="relative z-10 mx-auto w-full max-w-[1560px] px-4 sm:px-8 lg:px-12">
        {/* Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-orange-safety/30 bg-orange-safety/10 px-3.5 py-1 text-xs font-mono text-orange-400 backdrop-blur-md">
            <span>MULTI-ENGINE INTEGRATION MATRIX</span>
            <span className="h-1.5 w-1.5 rounded-full bg-orange-safety" />
            <span>9 VERIFIED ADAPTERS</span>
          </div>

          <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight leading-tight">
            Supported Platforms &amp; Enterprise ATS Engines
          </h2>

          <p className="text-base sm:text-lg text-slate-300 max-w-2xl mx-auto leading-relaxed">
            Every adapter corresponds to verified automation logic in the JobPilot desktop engine. Zero mock APIs, zero third-party cloud scrapers.
          </p>

          {/* Dual-Deck Category Filter Switcher */}
          <div className="pt-2 flex justify-center w-full">
            <div className="inline-flex flex-wrap sm:flex-nowrap items-center justify-center p-1 rounded-xl bg-slate-900 border border-slate-800 font-mono text-xs shadow-inner max-w-full gap-1">
              <button
                type="button"
                onClick={() => setActiveTab("all")}
                className={`px-3 sm:px-4 py-1.5 rounded-lg transition-all ${
                  activeTab === "all"
                    ? "bg-slate-800 text-white font-semibold shadow-sm"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                All Supported ({JOB_PORTALS.length + ENTERPRISE_ATS.length})
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("portals")}
                className={`px-3 sm:px-4 py-1.5 rounded-lg transition-all ${
                  activeTab === "portals"
                    ? "bg-slate-800 text-white font-semibold shadow-sm"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Job Portals ({JOB_PORTALS.length})
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("ats")}
                className={`px-3 sm:px-4 py-1.5 rounded-lg transition-all ${
                  activeTab === "ats"
                    ? "bg-slate-800 text-white font-semibold shadow-sm"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Enterprise ATS ({ENTERPRISE_ATS.length})
              </button>
            </div>
          </div>
        </div>

        {/* DUAL DECK 1: Public Job Portals (5 Platforms) */}
        {(activeTab === "all" || activeTab === "portals") && (
          <div className="mt-14 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
              <div className="flex items-center gap-2">
                <Globe className="h-4 w-4 text-cyan-400" />
                <h3 className="font-mono text-xs font-bold text-slate-200 uppercase tracking-wider">
                  Major Job Portals &amp; Career Networks
                </h3>
              </div>
              <span className="text-[11px] font-mono text-slate-400">
                {JOB_PORTALS.length} Engines • Real-Time Discovery &amp; Apply
              </span>
            </div>

            {/* 5-Column Balanced Grid (Zero Orphaned Cards) */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-5">
              {JOB_PORTALS.map((portal) => (
                <PlatformCard key={portal.id} item={portal} />
              ))}
            </div>
          </div>
        )}

        {/* DUAL DECK 2: Enterprise ATS Systems (4 Platforms) */}
        {(activeTab === "all" || activeTab === "ats") && (
          <div className="mt-14 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-orange-safety" />
                <h3 className="font-mono text-xs font-bold text-slate-200 uppercase tracking-wider">
                  Enterprise Applicant Tracking Systems (ATS)
                </h3>
              </div>
              <span className="text-[11px] font-mono text-slate-400">
                Universal Agent State Machine • Iframe Traversals
              </span>
            </div>

            {/* 4-Column Balanced Grid (Zero Orphaned Cards) */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {ENTERPRISE_ATS.map((ats) => (
                <PlatformCard key={ats.id} item={ats} />
              ))}
            </div>
          </div>
        )}

        {/* Bottom Local Verification Callout */}
        <div className="mt-12 rounded-2xl border border-slate-800/90 bg-slate-900/40 p-5 flex flex-col sm:flex-row items-center justify-between gap-4 font-mono text-xs text-slate-400">
          <div className="flex items-center gap-3">
            <Shield className="h-5 w-5 text-emerald-400 shrink-0" />
            <p className="text-slate-300">
              <strong className="text-white">Deterministic Execution:</strong> All {JOB_PORTALS.length + ENTERPRISE_ATS.length} platform automations run through local browser sessions using your master candidate profile. Credentials never leave your machine.
            </p>
          </div>
          <a
            href="#automation-demos"
            className="shrink-0 text-orange-400 hover:text-orange-300 flex items-center gap-1.5 font-semibold transition-colors"
          >
            <span>Watch Live Demos</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </a>
        </div>

      </div>
    </section>
  );
}
