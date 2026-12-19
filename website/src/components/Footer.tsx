"use client";

import React, { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Terminal, Shield, Download, Zap, ExternalLink, Mail, Copy, Check } from "lucide-react";

export function Footer() {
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
    <footer className="relative z-20 border-t border-slate-800 bg-slate-950 py-14">
      <div className="mx-auto w-full max-w-[1560px] px-4 sm:px-8 lg:px-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 pb-12 border-b border-slate-800">
          
          {/* Brand Info */}
          <div className="md:col-span-2 space-y-4">
            <div className="flex items-center gap-3">
              <div className="relative w-9 h-9 rounded-lg bg-slate-900 border border-slate-700/80 p-1 flex items-center justify-center shadow-md">
                <Image
                  src="/brand/jobpilot-symbol-dark.svg"
                  alt="JobPilot Mascot Icon"
                  width={28}
                  height={28}
                  className="drop-shadow-sm"
                />
              </div>
              <span className="font-sans text-xl font-black tracking-tight text-white">
                Job<span className="text-orange-safety">Pilot</span>
              </span>
            </div>
            <p className="max-w-md text-sm text-slate-400 leading-relaxed">
              A Fayvion AI product. Autonomous career discovery and application cockpit built with Python and PySide6 for local-first privacy, deterministic Q&amp;A resolution, and human-verified automation.
            </p>
            <div className="flex items-center gap-3 text-xs font-mono text-slate-500 pt-2">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              <span>CORE v0.5.0</span>
              <span>•</span>
              <span>FAYVION AI DESKTOP</span>
            </div>
          </div>

          {/* Product Links */}
          <div className="space-y-3">
            <div className="text-xs font-mono uppercase tracking-wider text-slate-300 font-semibold">
              On-Page Sections
            </div>
            <ul className="space-y-2 text-sm text-slate-400">
              <li>
                <Link href="#automation-demos" className="hover:text-white transition-colors text-orange-400 font-medium flex items-center gap-1.5">
                  <Zap className="h-3.5 w-3.5" />
                  <span>Automation Demos</span>
                </Link>
              </li>
              <li>
                <Link href="#showcase" className="hover:text-white transition-colors">
                  Desktop UI Showcase
                </Link>
              </li>
              <li>
                <Link href="#workflow" className="hover:text-white transition-colors">
                  Autonomous Flow
                </Link>
              </li>
              <li>
                <Link href="#platforms" className="hover:text-white transition-colors">
                  Supported Platforms
                </Link>
              </li>
              <li>
                <Link href="#downloads" className="hover:text-white transition-colors">
                  Desktop Releases
                </Link>
              </li>
              <li>
                <Link href="/docs" className="hover:text-white transition-colors text-cyan-400">
                  Documentation (/docs)
                </Link>
              </li>
            </ul>
          </div>

          {/* Engineering & Trust Links */}
          <div className="space-y-3">
            <div className="text-xs font-mono uppercase tracking-wider text-slate-300 font-semibold">
              Trust & Source
            </div>
            <ul className="space-y-2 text-sm text-slate-400">
              <li>
                <Link href="#architecture" className="hover:text-white transition-colors">
                  Local-First Security
                </Link>
              </li>
              <li>
                <Link href="#architecture" className="hover:text-white transition-colors">
                  System Architecture & FAQ
                </Link>
              </li>
              <li>
                <a
                  href="https://fayvionai.com"
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-white transition-colors flex items-center gap-1.5"
                >
                  <ExternalLink className="h-3.5 w-3.5 text-orange-safety" />
                  <span>Fayvion AI (fayvionai.com)</span>
                </a>
              </li>
              <li>
                <div className="flex items-center gap-2">
                  <a
                    href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("JobPilot Inquiry")}`}
                    className="hover:text-white transition-colors flex items-center gap-1.5"
                  >
                    <Mail className="h-3.5 w-3.5 text-cyan-400" />
                    <span>{CONTACT_EMAIL}</span>
                  </a>
                  <button
                    type="button"
                    onClick={handleCopyEmail}
                    aria-label="Copy contact email address"
                    title="Copy email address"
                    className="rounded border border-slate-700 bg-slate-900 p-1 text-slate-400 hover:text-white hover:border-slate-600 transition-colors cursor-pointer"
                  >
                    {copied ? (
                      <Check className="h-3 w-3 text-emerald-400" />
                    ) : (
                      <Copy className="h-3 w-3" />
                    )}
                  </button>
                </div>
              </li>
              <li>
                <Link
                  href="#downloads"
                  className="hover:text-white transition-colors flex items-center gap-1.5 text-orange-400"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Download macOS, Windows &amp; Linux</span>
                </Link>
              </li>
            </ul>
          </div>

        </div>

        {/* Bottom Attribution */}
        <div className="pt-8 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-500 gap-4">
          <p>
            © {new Date().getFullYear()}{" "}
            <a
              href="https://fayvionai.com"
              target="_blank"
              rel="noreferrer"
              className="text-slate-300 hover:text-white underline underline-offset-4 transition-colors"
            >
              Fayvion AI
            </a>
            . JobPilot is a Fayvion AI product. All rights reserved.
          </p>
          <div className="flex items-center gap-4">
            <Link href="#architecture" className="hover:underline">Privacy &amp; Security</Link>
            <span className="font-mono text-slate-600">•</span>
            <span className="font-mono">
              Designed for Desktop Reliability
            </span>
          </div>
        </div>
      </div>
    </footer>
  );
}
