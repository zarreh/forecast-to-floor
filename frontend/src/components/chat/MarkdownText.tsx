import "@assistant-ui/react-markdown/styles/dot.css";

import { MarkdownTextPrimitive, memoizeMarkdownComponents, useIsMarkdownCodeBlock } from "@assistant-ui/react-markdown";
import { memo } from "react";
import remarkGfm from "remark-gfm";

import { cn } from "@/lib/utils";

import { stripThinking } from "./history";

/** Hide a streaming <think> block (open but not yet closed) as well as finished ones. */
function preprocess(text: string): string {
  const stripped = stripThinking(text);
  const open = stripped.indexOf("<think>");
  return open >= 0 ? stripped.slice(0, open) : stripped;
}

const components = memoizeMarkdownComponents({
  h1: ({ className, ...p }) => <h1 className={cn("mt-4 mb-2 text-base font-semibold first:mt-0", className)} {...p} />,
  h2: ({ className, ...p }) => <h2 className={cn("mt-4 mb-2 text-[15px] font-semibold first:mt-0", className)} {...p} />,
  h3: ({ className, ...p }) => <h3 className={cn("mt-3 mb-1.5 text-sm font-semibold first:mt-0", className)} {...p} />,
  p: ({ className, ...p }) => <p className={cn("my-2.5 leading-relaxed first:mt-0 last:mb-0", className)} {...p} />,
  a: ({ className, ...p }) => (
    <a className={cn("text-brand underline underline-offset-2", className)} target="_blank" rel="noreferrer" {...p} />
  ),
  ul: ({ className, ...p }) => <ul className={cn("marker:text-muted-foreground my-2.5 ms-5 list-disc [&>li]:mt-1", className)} {...p} />,
  ol: ({ className, ...p }) => <ol className={cn("marker:text-muted-foreground my-2.5 ms-5 list-decimal [&>li]:mt-1", className)} {...p} />,
  blockquote: ({ className, ...p }) => (
    <blockquote className={cn("text-muted-foreground my-2.5 border-s-2 ps-3", className)} {...p} />
  ),
  table: ({ className, ...p }) => (
    <div className="my-3 overflow-x-auto rounded-lg border">
      <table className={cn("w-full border-collapse text-[12.5px]", className)} {...p} />
    </div>
  ),
  th: ({ className, ...p }) => <th className={cn("bg-muted px-2.5 py-1.5 text-start font-medium", className)} {...p} />,
  td: ({ className, ...p }) => <td className={cn("border-t px-2.5 py-1.5 tabular-nums", className)} {...p} />,
  hr: ({ className, ...p }) => <hr className={cn("my-3", className)} {...p} />,
  // Charts come from tool results. A model sometimes writes an image link (e.g. a placeholder
  // chart URL); loading it would show nothing useful and call a third-party server.
  img: () => null,
  strong: ({ className, ...p }) => <strong className={cn("font-semibold", className)} {...p} />,
  pre: ({ className, ...p }) => (
    <pre className={cn("bg-muted my-2.5 overflow-x-auto rounded-lg p-3 font-mono text-[12px] leading-relaxed", className)} {...p} />
  ),
  code: function Code({ className, ...p }) {
    const block = useIsMarkdownCodeBlock();
    return <code className={cn(!block && "bg-muted rounded px-1 py-0.5 font-mono text-[0.85em]", className)} {...p} />;
  },
});

function MarkdownTextImpl() {
  return (
    <MarkdownTextPrimitive
      remarkPlugins={[remarkGfm]}
      className="aui-md text-[14px]"
      components={components}
      preprocess={preprocess}
      smooth
    />
  );
}

export const MarkdownText = memo(MarkdownTextImpl);
