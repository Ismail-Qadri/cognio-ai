import type { Metadata } from "next";
import "@fontsource-variable/atkinson-hyperlegible-next";
import "@fontsource-variable/bricolage-grotesque";
import "./globals.css";

export const metadata: Metadata = {
  title: "Cognio AI",
  description: "Ask a question and get a clear answer.",
};

// Runs before the page is drawn, so a dark-mode reader never sees a white flash. Dark is the default.
const SET_THEME = `
try { var saved = localStorage.getItem("cognio.theme") } catch (e) {}
document.documentElement.dataset.theme =
  saved || "dark"
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SET_THEME }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
