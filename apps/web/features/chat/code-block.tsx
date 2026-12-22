import { isValidElement, useRef, type ReactNode } from "react";

import { CopyButton } from "./copy-button";

/** Replaces the plain <pre> in answers with a block that names its language and can be copied. */
export function CodeBlock({ children }: { children?: ReactNode }) {
  const pre = useRef<HTMLPreElement>(null);
  const className = isValidElement<{ className?: string }>(children)
    ? (children.props.className ?? "")
    : "";
  const language = /language-(\S+)/.exec(className)?.[1] ?? "Code";

  return (
    <div className="code-block overflow-hidden rounded-lg bg-(--code) text-white">
      <div className="flex items-center justify-between border-b border-white/15 py-1 pr-1 pl-4 text-sm">
        <span className="text-white/75">{language}</span>
        <CopyButton
          label="Copy code"
          getText={() => pre.current?.textContent ?? ""}
          className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-white/85 hover:bg-white/10"
        />
      </div>
      <pre ref={pre} tabIndex={0} className="focus-visible:-outline-offset-2">
        {children}
      </pre>
    </div>
  );
}
