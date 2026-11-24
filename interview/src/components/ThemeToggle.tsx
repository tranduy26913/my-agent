"use client";

import { useEffect, useState } from "react";

type Mode = "light" | "dark" | "system";

const KEY = "theme";
const OPTIONS: { mode: Mode; icon: string; label: string }[] = [
  { mode: "light", icon: "☀️", label: "Sáng" },
  { mode: "system", icon: "🖥️", label: "Theo hệ thống" },
  { mode: "dark", icon: "🌙", label: "Tối" },
];

function apply(mode: Mode) {
  const dark = mode === "dark" || (mode === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

export function ThemeToggle() {
  const [mode, setMode] = useState<Mode | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem(KEY);
    setMode(saved === "light" || saved === "dark" ? saved : "system");
  }, []);

  // Khi đang ở "theo hệ thống", đổi theme ngay khi hệ điều hành đổi.
  useEffect(() => {
    if (mode !== "system") return;
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => apply("system");
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [mode]);

  function choose(next: Mode) {
    setMode(next);
    if (next === "system") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, next);
    apply(next);
  }

  return (
    <div className="theme-toggle" role="group" aria-label="Giao diện">
      {OPTIONS.map((o) => (
        <button
          key={o.mode}
          type="button"
          title={o.label}
          aria-label={o.label}
          aria-pressed={mode === o.mode}
          onClick={() => choose(o.mode)}
        >
          {o.icon}
        </button>
      ))}
    </div>
  );
}
