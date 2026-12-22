import { Moon, Sun } from "lucide-react";

/** Both labels are rendered and CSS shows the right one, so the server needn't know the theme. */
export function ThemeToggle({ className }: { className: string }) {
  function toggle() {
    const root = document.documentElement;
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    try {
      localStorage.setItem("cognio.theme", theme);
    } catch {
      // Without storage, the choice lasts until the page is refreshed.
    }
  }

  return (
    <button type="button" onClick={toggle} className={className}>
      <span className="flex items-center gap-2.5 in-data-[theme=dark]:hidden">
        <Moon size={18} aria-hidden />
        Use dark mode
      </span>
      <span className="hidden items-center gap-2.5 in-data-[theme=dark]:flex">
        <Sun size={18} aria-hidden />
        Use light mode
      </span>
    </button>
  );
}
