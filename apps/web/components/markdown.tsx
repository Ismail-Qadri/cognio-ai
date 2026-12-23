import ReactMarkdown, { type Components, type Options } from "react-markdown";
import remarkGfm from "remark-gfm";

/**
 * Shows text that an AI wrote. A harmful document can make an AI write a dangerous address:
 * - An image loads by itself, so its address could send private text to a stranger. We show a link.
 * - A link's words can hide where it goes. We show the website's name behind it.
 */
const SAFE: Components = {
  img: ({ src, alt }) =>
    typeof src === "string" ? <SafeLink href={src}>{alt || "Image"}</SafeLink> : null,
  a: ({ href, children }) => <SafeLink href={href}>{children}</SafeLink>,
};

export function Markdown({
  children,
  components,
  rehypePlugins,
}: Pick<Options, "components" | "rehypePlugins"> & { children: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      rehypePlugins={rehypePlugins}
      components={{ ...components, ...SAFE }}
    >
      {children}
    </ReactMarkdown>
  );
}

function SafeLink({ href, children }: { href?: string; children: React.ReactNode }) {
  const site = websiteOf(href);
  const isShown = typeof children === "string" && site !== null && children.includes(site);
  return (
    <>
      <a href={href} target="_blank" rel="noreferrer">
        {children}
      </a>
      {site && !isShown && <span className="text-soft"> ({site})</span>}
    </>
  );
}

function websiteOf(href?: string): string | null {
  try {
    return new URL(href ?? "").hostname.replace(/^www\./, "") || null;
  } catch {
    return null; // Links inside the page have no website.
  }
}
