"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  ChevronRight,
  Download,
  Mail,
  Menu,
  Search,
  X,
} from "lucide-react";
import {
  DOC_PAGES,
  DOC_SECTIONS,
  getAdjacentDocs,
  type DocPage,
} from "@/lib/docs";
import { DocRenderer } from "@/components/docs/DocRenderer";

export function DocsShell({ page }: { page: DocPage }) {
  const [query, setQuery] = useState("");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const searchResults = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return DOC_PAGES.filter((p) => {
      if (
        p.title.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        p.sectionTitle.toLowerCase().includes(q)
      ) {
        return true;
      }
      return p.blocks.some((b) => {
        if (b.type === "heading" || b.type === "paragraph") {
          return b.text.toLowerCase().includes(q);
        }
        if (b.type === "callout") {
          return (
            b.title.toLowerCase().includes(q) ||
            b.text.toLowerCase().includes(q)
          );
        }
        return false;
      });
    }).slice(0, 6);
  }, [query]);

  const headings = useMemo(
    () =>
      page.blocks.filter(
        (b): b is Extract<typeof b, { type: "heading" }> =>
          b.type === "heading" && b.level === 2
      ),
    [page.blocks]
  );

  const { prev, next } = useMemo(
    () => getAdjacentDocs(page.slug),
    [page.slug]
  );

  const renderSidebarNav = (onNavigate?: () => void) => (
    <nav aria-label="Documentation sections" className="space-y-6">
      {DOC_SECTIONS.map((section) => (
        <div key={section.id} className="space-y-2">
          <div className="px-3 text-[11px] font-mono font-semibold uppercase tracking-wider text-slate-400">
            {section.title}
          </div>
          <ul className="space-y-1">
            {section.slugs.map((slug) => {
              const item = DOC_PAGES.find((p) => p.slug === slug);
              if (!item) return null;
              const isActive = item.slug === page.slug;
              const href = slug === "quick-start" ? "/docs" : `/docs/${slug}`;
              return (
                <li key={slug}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors ${
                      isActive
                        ? "bg-orange-safety/15 text-orange-400 font-semibold border border-orange-safety/30"
                        : "text-slate-300 hover:bg-slate-900 hover:text-white border border-transparent"
                    }`}
                  >
                    <span className="truncate">{item.title}</span>
                    {isActive && (
                      <ChevronRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-obsidian text-slate-100 flex flex-col">
      {/* Top Docs Header */}
      <header className="sticky top-0 z-40 border-b border-slate-800 bg-obsidian/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(!mobileNavOpen)}
              className="lg:hidden rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 hover:text-white cursor-pointer"
              aria-label="Toggle documentation menu"
            >
              {mobileNavOpen ? (
                <X className="h-5 w-5" />
              ) : (
                <Menu className="h-5 w-5" />
              )}
            </button>

            <Link href="/" className="flex items-center gap-2.5 shrink-0">
              <Image
                src="/brand/jobpilot-symbol-dark.svg"
                alt="JobPilot"
                width={28}
                height={28}
              />
              <span className="font-display text-lg font-bold text-white">
                Job<span className="text-orange-safety">Pilot</span>
              </span>
            </Link>

            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] font-mono text-slate-300">
              <BookOpen className="h-3 w-3 text-orange-safety" aria-hidden="true" />
              Docs
            </span>
          </div>

          {/* Search Bar */}
          <div className="relative flex-1 max-w-md">
            <div className="relative flex items-center">
              <Search
                className="pointer-events-none absolute left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                ref={searchRef}
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search docs (Ctrl+K)..."
                aria-label="Search documentation"
                className="w-full rounded-lg border border-slate-800 bg-slate-900/90 py-1.5 pl-9 pr-14 text-sm text-slate-100 placeholder:text-slate-500 focus:border-orange-safety focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  className="absolute right-2 rounded px-1.5 py-0.5 text-[11px] font-mono text-slate-400 hover:text-white cursor-pointer"
                >
                  Clear
                </button>
              )}
            </div>

            {query.trim() && (
              <div className="absolute left-0 right-0 top-full mt-2 overflow-hidden rounded-xl border border-slate-700 bg-slate-900 shadow-2xl z-50">
                {searchResults.length > 0 ? (
                  <ul className="divide-y divide-slate-800">
                    {searchResults.map((res) => (
                      <li key={res.slug}>
                        <Link
                          href={res.slug === "quick-start" ? "/docs" : `/docs/${res.slug}`}
                          onClick={() => setQuery("")}
                          className="block px-4 py-3 hover:bg-slate-800/70 transition-colors"
                        >
                          <div className="text-[11px] font-mono text-orange-400">
                            {res.sectionTitle}
                          </div>
                          <div className="text-sm font-semibold text-white">
                            {res.title}
                          </div>
                          <div className="text-xs text-slate-400 line-clamp-1">
                            {res.description}
                          </div>
                        </Link>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <div className="px-4 py-3 text-xs text-slate-400">
                    No matching guides for &ldquo;{query}&rdquo;.
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="hidden md:flex items-center gap-3 shrink-0">
            <Link
              href="/#downloads"
              className="inline-flex items-center gap-1.5 rounded-lg bg-orange-safety px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-orange-hover transition-colors"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Download</span>
            </Link>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileNavOpen && (
          <div className="lg:hidden border-t border-slate-800 bg-obsidian-surface px-4 py-5 max-h-[75vh] overflow-y-auto">
            {renderSidebarNav(() => setMobileNavOpen(false))}
          </div>
        )}
      </header>

      {/* Main 3-Column Layout */}
      <div className="mx-auto flex w-full max-w-[1440px] flex-1 gap-8 px-4 sm:px-6 lg:px-8 py-8">
        {/* Left Sidebar */}
        <aside className="hidden lg:block w-64 shrink-0">
          <div className="sticky top-24 max-h-[calc(100vh-7rem)] overflow-y-auto pr-2">
            {renderSidebarNav()}
          </div>
        </aside>

        {/* Center Article */}
        <main className="min-w-0 flex-1 max-w-[780px]">
          {/* Breadcrumb */}
          <div className="mb-4 flex flex-wrap items-center gap-2 text-xs font-mono text-slate-400">
            <Link href="/" className="hover:text-white transition-colors">
              Home
            </Link>
            <span>/</span>
            <Link href="/docs" className="hover:text-white transition-colors">
              Docs
            </Link>
            <span>/</span>
            <span className="text-slate-300">{page.sectionTitle}</span>
            <span>/</span>
            <span className="text-orange-400">{page.title}</span>
          </div>

          <header className="mb-8 space-y-3">
            <div className="text-xs font-mono text-slate-400">
              {page.sectionTitle} • {page.readTime}
            </div>
            <h1 className="text-3xl sm:text-4xl font-bold text-white tracking-tight">
              {page.title}
            </h1>
            <p className="text-base sm:text-lg text-slate-300 leading-relaxed">
              {page.description}
            </p>
          </header>

          <article>
            <DocRenderer blocks={page.blocks} />
          </article>

          {/* Prev / Next Footer */}
          <nav
            aria-label="Pagination"
            className="mt-12 grid grid-cols-1 sm:grid-cols-2 gap-4 border-t border-slate-800 pt-8"
          >
            {prev ? (
              <Link
                href={prev.slug === "quick-start" ? "/docs" : `/docs/${prev.slug}`}
                className="group rounded-xl border border-slate-800 bg-slate-900/50 p-4 hover:border-slate-700 transition-colors"
              >
                <div className="flex items-center gap-1.5 text-xs font-mono text-slate-400">
                  <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </div>
                <div className="mt-1 text-sm font-semibold text-white group-hover:text-orange-400 transition-colors">
                  {prev.title}
                </div>
              </Link>
            ) : (
              <div />
            )}

            {next ? (
              <Link
                href={next.slug === "quick-start" ? "/docs" : `/docs/${next.slug}`}
                className="group rounded-xl border border-slate-800 bg-slate-900/50 p-4 text-right hover:border-slate-700 transition-colors"
              >
                <div className="flex items-center justify-end gap-1.5 text-xs font-mono text-slate-400">
                  <span>Next</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </div>
                <div className="mt-1 text-sm font-semibold text-white group-hover:text-orange-400 transition-colors">
                  {next.title}
                </div>
              </Link>
            ) : (
              <div />
            )}
          </nav>
        </main>

        {/* Right Table of Contents */}
        <aside className="hidden xl:block w-56 shrink-0">
          <div className="sticky top-24 space-y-6">
            {headings.length > 0 && (
              <div className="space-y-3">
                <div className="text-[11px] font-mono font-semibold uppercase tracking-wider text-slate-400">
                  On this page
                </div>
                <ul className="space-y-2 border-l border-slate-800 pl-3 text-xs">
                  {headings.map((h) => (
                    <li key={h.id}>
                      <a
                        href={`#${h.id}`}
                        className="block text-slate-400 hover:text-white transition-colors"
                      >
                        {h.text}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 space-y-2">
              <div className="text-xs font-semibold text-white">
                Need Help?
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                Reach the Fayvion AI team directly with your System Doctor output.
              </p>
              <a
                href="mailto:jobpilot@fayvionai.com?subject=JobPilot%20Support"
                className="inline-flex items-center gap-1.5 text-xs font-mono text-cyan-400 hover:text-cyan-300"
              >
                <Mail className="h-3.5 w-3.5" aria-hidden="true" />
                <span>jobpilot@fayvionai.com</span>
              </a>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
