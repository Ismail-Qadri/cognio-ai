import { RotateCcw } from "lucide-react";
import { memo } from "react";
import Markdown, { type Components } from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";

import { MapCard } from "@/features/maps/map-card";
import { ApprovalCard } from "./approval-card";
import { CodeBlock } from "./code-block";
import { CopyButton } from "./copy-button";
import { Sources } from "./sources";
import { Steps } from "./steps";
import type { Exchange } from "./types";

const COMPONENTS: Components = {
  pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
};

const ACTION =
  "flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm text-soft hover:bg-tint hover:text-ink";

type Props = {
  exchange: Exchange;
  onAskAgain?: () => void;
  onDecide?: (approved: boolean) => void; // Left out while another reply is being written.
};

export const ExchangeView = memo(function ExchangeView({
  exchange,
  onAskAgain,
  onDecide,
}: Props) {
  const { question, answer, status, error } = exchange;
  const isShort = question.length <= 120;

  return (
    <article className="border-t border-line py-9 first:border-t-0">
      <h2
        className={`wrap-anywhere whitespace-pre-wrap ${
          isShort
            ? "font-display text-2xl leading-tight font-bold sm:text-[1.75rem]"
            : "max-h-72 overflow-y-auto rounded-lg bg-tint px-4 py-3"
        }`}
      >
        {question}
      </h2>

      <div className="mt-5">
        {exchange.steps && <Steps steps={exchange.steps} isWriting={status === "writing"} />}
        {status === "writing" && !answer && (
          <p className="waiting text-soft">
            {exchange.mode === "documents" && !exchange.sources ? "Searching your documents" : "Thinking"}
          </p>
        )}
        {answer && (
          <div className="answer wrap-anywhere" data-writing={status === "writing"}>
            <Markdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeHighlight]}
              components={COMPONENTS}
            >
              {answer}
            </Markdown>
          </div>
        )}
        {exchange.maps?.map((map, index) => <MapCard key={index} map={map} />)}
        {status === "waiting" && exchange.approval && (
          <ApprovalCard approval={exchange.approval} onDecide={onDecide} />
        )}
        {status !== "writing" && status !== "waiting" && exchange.sources && (
          <Sources answer={answer} sources={exchange.sources} />
        )}
        {status === "stopped" && <p className="mt-4 text-soft">You stopped this answer.</p>}
        {status === "cut-off" && (
          <p className="mt-4 text-soft">
            This answer reached its length limit. Ask Cognio AI to continue.
          </p>
        )}
        {status === "failed" && (
          <p role="alert" className="mt-4 text-alert">
            {error}
          </p>
        )}
      </div>

      {status !== "writing" && status !== "waiting" && (
        <div className="mt-4 -ml-2.5 flex flex-wrap gap-1">
          {answer && <CopyButton label="Copy answer" getText={() => answer} className={ACTION} />}
          {onAskAgain && (
            <button type="button" onClick={onAskAgain} className={ACTION}>
              <RotateCcw size={16} aria-hidden />
              Try again
            </button>
          )}
        </div>
      )}
    </article>
  );
});
