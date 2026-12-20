"use client";

import { memo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { customerReplyText, remarkReplyEmails } from "@/lib/reply-format";

export const MarkdownMessage = memo(function MarkdownMessage({ content }: { content: string }) {
  return (
    <div className="text-sm leading-relaxed text-zinc-200 space-y-2.5 break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkReplyEmails]}
        components={{
          h1: ({ children }) => (
            <h1 className="text-base font-semibold text-zinc-100 mt-3 mb-1">{children}</h1>
          ),
          h2: ({ children }) => (
            <h2 className="text-[15px] font-semibold text-zinc-100 mt-3 mb-1">{children}</h2>
          ),
          h3: ({ children }) => (
            <h3 className="text-sm font-semibold text-zinc-100 mt-2.5 mb-1">{children}</h3>
          ),
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          strong: ({ children }) => (
            <strong className="font-semibold text-white">{children}</strong>
          ),
          em: ({ children }) => <em className="italic text-zinc-300">{children}</em>,
          ul: ({ children }) => (
            <ul className="list-disc pl-5 space-y-1 text-zinc-200">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="list-decimal pl-5 space-y-1 text-zinc-200">{children}</ol>
          ),
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-white/20 pl-3 text-zinc-300 italic">
              {children}
            </blockquote>
          ),
          code: ({ className, children }) => {
            const isBlock = Boolean(className);
            if (isBlock) {
              return (
                <code className="block font-mono text-xs bg-black/50 border border-white/10 rounded-lg p-3 overflow-x-auto text-zinc-200">
                  {children}
                </code>
              );
            }
            return (
              <code className="font-mono text-[12px] px-1.5 py-0.5 rounded bg-white/[0.08] border border-white/[0.08] text-zinc-100">
                {children}
              </code>
            );
          },
          pre: ({ children }) => <pre className="my-2">{children}</pre>,
          table: ({ children }) => (
            <div className="overflow-x-auto my-2 rounded-lg border border-white/10">
              <table className="w-full text-xs text-left border-collapse">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-white/[0.06] text-zinc-100 font-semibold">{children}</thead>
          ),
          th: ({ children }) => (
            <th className="px-3 py-2 border-b border-white/10">{children}</th>
          ),
          td: ({ children }) => (
            <td className="px-3 py-2 border-b border-white/[0.06] text-zinc-300">{children}</td>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="text-blue-400 underline underline-offset-2 hover:text-blue-300"
            >
              {children}
            </a>
          ),
          hr: () => <hr className="border-white/10 my-2" />,
        }}
      >
        {customerReplyText(content)}
      </ReactMarkdown>
    </div>
  );
});
