import { existsSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

// Runs from a fresh checkout in CI, so these fail if public/ is not committed.
const FRONTEND_ROOT = path.resolve(__dirname, "../..");
const PUBLIC_DIR = path.join(FRONTEND_ROOT, "public");

function lines(file: string): string[] {
  return readFileSync(path.join(FRONTEND_ROOT, file), "utf8")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith("#"));
}

describe("frontend public assets", () => {
  it("ships the public directory the production image copies", () => {
    const copiesPublic = lines("Dockerfile").some((line) => /^COPY .*\/app\/public \.\/public$/.test(line));

    expect(copiesPublic).toBe(true);
    expect(existsSync(PUBLIC_DIR) && statSync(PUBLIC_DIR).isDirectory()).toBe(true);
  });

  it("does not exclude public from git or the Docker build context", () => {
    const ignored = [...lines(".gitignore"), ...lines(".dockerignore")];

    expect(ignored.filter((entry) => /^\/?public\/?(\*\*?)?$/.test(entry))).toEqual([]);
  });

  it("has every root-relative icon referenced by the root layout", () => {
    const layout = readFileSync(path.join(FRONTEND_ROOT, "src/app/layout.tsx"), "utf8");
    const icons = [...layout.matchAll(/icon:\s*"(\/[^"]+)"/g)].flatMap((match) => (match[1] ? [match[1]] : []));

    expect(icons).toContain("/favicon.svg");
    for (const icon of icons) {
      expect(existsSync(path.join(PUBLIC_DIR, icon)), icon).toBe(true);
    }
  });

  it("keeps the favicon a well-formed SVG", () => {
    const svg = readFileSync(path.join(PUBLIC_DIR, "favicon.svg"), "utf8");

    expect(svg).toMatch(/^<svg [^>]*xmlns="http:\/\/www\.w3\.org\/2000\/svg"/);
    expect(svg.trim().endsWith("</svg>")).toBe(true);
  });
});
