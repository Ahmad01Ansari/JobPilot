"use client";

import React, { useState } from "react";
import Image from "next/image";
import { AlertTriangle, Check, Copy, Info, Lightbulb } from "lucide-react";
import type { DocBlock } from "@/lib/docs";

function CopyableCodeBlock({
  label,
  code,
}: {
  label?: string;
  code: string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      navigator.clipboard.writeText(code).catch(() => {});
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="my-5 overflow-hidden rounded-xl border border-slate-800 bg-obsidian-deep">
      <div className="flex items-center justify-between border-b border-slate-800/80 bg-slate-900/60 px-4 py-2">
        <span className="text-xs font-mono text-slate-400">
          {label || "Terminal"}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-mono text-slate-300 hover:border-slate-600 hover:text-white transition-colors cursor-pointer"
          aria-label="Copy code snippet"
        >
          {copied ? (
            <>
              <Check className="h-3 w-3 text-emerald-400" aria-hidden="true" />
              <span className="text-emerald-400">Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" aria-hidden="true" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="overflow-x-auto p-4 text-xs sm:text-sm font-mono text-slate-200 leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export function DocRenderer({ blocks }: { blocks: DocBlock[] }) {
  return (
    <div className="space-y-5">
      {blocks.map((block, index) => {
        switch (block.type) {
          case "heading":
            if (block.level === 2) {
              return (
                <h2
                  key={block.id}
                  id={block.id}
                  className="scroll-mt-24 pt-6 border-t border-slate-800/80 text-xl sm:text-2xl font-bold text-white tracking-tight"
                >
                  {block.text}
                </h2>
              );
            }
            return (
              <h3
                key={block.id}
                id={block.id}
                className="scroll-mt-24 pt-3 text-lg font-semibold text-white tracking-tight"
              >
                {block.text}
              </h3>
            );

          case "paragraph":
            return (
              <p
                key={index}
                className="text-sm sm:text-base text-slate-300 leading-relaxed max-w-[68ch]"
              >
                {block.text}
              </p>
            );

          case "steps":
            return (
              <ol key={index} className="my-4 space-y-3">
                {block.items.map((step, i) => (
                  <li
                    key={i}
                    className="flex gap-4 rounded-xl border border-slate-800/90 bg-slate-900/50 p-4"
                  >
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-orange-safety/40 bg-orange-safety/15 text-xs font-mono font-bold text-orange-400">
                      {i + 1}
                    </span>
                    <div className="space-y-1">
                      <div className="text-sm font-semibold text-white">
                        {step.title}
                      </div>
                      <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                        {step.detail}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            );

          case "bullets":
            return (
              <ul
                key={index}
                className="my-3 space-y-2 pl-5 list-disc marker:text-orange-safety text-sm sm:text-base text-slate-300 leading-relaxed"
              >
                {block.items.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            );

          case "code":
            return (
              <CopyableCodeBlock
                key={index}
                label={block.label}
                code={block.code}
              />
            );

          case "callout": {
            const styles = {
              info: {
                wrap: "border-cyan-500/30 bg-cyan-950/20",
                icon: <Info className="h-4 w-4 text-cyan-400 shrink-0 mt-0.5" aria-hidden="true" />,
                title: "text-cyan-300",
              },
              tip: {
                wrap: "border-emerald-500/30 bg-emerald-950/20",
                icon: <Lightbulb className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />,
                title: "text-emerald-300",
              },
              warning: {
                wrap: "border-amber-500/30 bg-amber-950/20",
                icon: <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />,
                title: "text-amber-300",
              },
            }[block.variant];

            return (
              <div
                key={index}
                className={`my-5 flex gap-3 rounded-xl border p-4 ${styles.wrap}`}
              >
                {styles.icon}
                <div className="space-y-1">
                  <div className={`text-sm font-semibold ${styles.title}`}>
                    {block.title}
                  </div>
                  <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                    {block.text}
                  </p>
                </div>
              </div>
            );
          }

          case "table":
            return (
              <div
                key={index}
                className="my-5 overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/50"
              >
                <table className="w-full text-left text-xs sm:text-sm">
                  <thead className="border-b border-slate-800 bg-slate-900/90 text-xs font-mono uppercase tracking-wider text-slate-300">
                    <tr>
                      {block.headers.map((h) => (
                        <th key={h} className="px-4 py-3 font-semibold">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 text-slate-300">
                    {block.rows.map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-slate-800/30">
                        {row.map((cell, cIdx) => (
                          <td
                            key={cIdx}
                            className={`px-4 py-3 align-top ${
                              cIdx === 0 ? "font-mono font-medium text-white whitespace-nowrap" : ""
                            }`}
                          >
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );

          case "image":
            return (
              <figure
                key={index}
                className="my-6 overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/60"
              >
                <Image
                  src={block.src}
                  alt={block.alt}
                  width={1280}
                  height={760}
                  className="w-full h-auto object-cover"
                />
                {block.caption && (
                  <figcaption className="border-t border-slate-800/80 px-4 py-2.5 text-xs font-mono text-slate-400">
                    {block.caption}
                  </figcaption>
                )}
              </figure>
            );

          default:
            return null;
        }
      })}
    </div>
  );
}
