"use client";

import { useEffect } from "react";

interface ShortcutOptions {
  /** When true, ignores shortcuts triggered while typing in an input/textarea. */
  ignoreInputs?: boolean;
  /** Disable conditionally. */
  enabled?: boolean;
}

/**
 * Lightweight global hotkey hook. Supports single key combos like:
 *   "mod+k", "mod+n", "shift+?", "/"
 * Where `mod` is ⌘ on macOS / Ctrl elsewhere.
 *
 * For sequence chords (e.g. "g d") fan out into two calls or use a chord
 * library — this hook intentionally stays small.
 */
export function useKeyboardShortcut(
  combo: string,
  handler: (e: KeyboardEvent) => void,
  { ignoreInputs = true, enabled = true }: ShortcutOptions = {},
) {
  useEffect(() => {
    if (!enabled) return;
    const parts = combo
      .toLowerCase()
      .split("+")
      .map((p) => p.trim());
    const needMod = parts.includes("mod");
    const needShift = parts.includes("shift");
    const needAlt = parts.includes("alt");
    const key = parts.filter((p) => !["mod", "shift", "alt"].includes(p))[0];

    function onKeyDown(e: KeyboardEvent) {
      if (ignoreInputs && isTypingTarget(e.target)) return;
      const mod = e.metaKey || e.ctrlKey;
      if (needMod !== mod) return;
      if (needShift !== e.shiftKey) return;
      if (needAlt !== e.altKey) return;
      if (e.key.toLowerCase() !== key) return;
      handler(e);
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [combo, handler, ignoreInputs, enabled]);
}

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
  if (target.isContentEditable) return true;
  return false;
}
