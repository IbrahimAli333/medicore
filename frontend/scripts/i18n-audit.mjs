#!/usr/bin/env node

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const roots = [
  "src/app/(auth)",
  "src/app/(dashboard)",
  "src/app/error.tsx",
  "src/app/not-found.tsx",
  "src/components/layout",
  "src/components/auth",
  "src/components/dashboard",
  "src/components/notifications",
  "src/components/shared",
  "src/components/reception",
  "src/components/appointments",
  "src/components/patients",
  "src/components/visits",
  "src/components/clinical",
  "src/components/laboratory",
  "src/components/imaging",
  "src/components/pharmacy",
  "src/components/billing",
  "src/components/insurance",
  "src/components/users",
  "src/components/audit",
];

const include = new Set([".tsx", ".ts"]);
const ignoredProps = new Set([
  "className",
  "key",
  "href",
  "id",
  "type",
  "value",
  "name",
  "variant",
  "size",
  "role",
  "width",
]);

function walk(path, files = []) {
  try {
    const stat = statSync(path);
    if (stat.isDirectory()) {
      for (const entry of readdirSync(path)) walk(join(path, entry), files);
    } else if (include.has(path.slice(path.lastIndexOf("."))) && !/\.test\.tsx?$/.test(path)) {
      // Test files assert on copy; they are not user-visible UI.
      files.push(path);
    }
  } catch {
    // Some optional component folders are absent in smaller installs.
  }
  return files;
}

function isLikelyVisible(line) {
  const trimmed = line.trim();
  if (!/[A-Za-z][A-Za-z ]{2,}/.test(trimmed)) return false;
  if (/^\s*(import|export|type|interface|\/\/|\*)\b/.test(trimmed)) return false;
  if (/^}/.test(trimmed) || /^<\//.test(trimmed)) return false;
  // Comment bodies (including JSX examples in JSDoc) and generic signatures ">(): Foo<T>".
  if (/^(\/\/|\/\*|\*)/.test(trimmed) || /^>\(/.test(trimmed)) return false;
  if (/\b(t|formatDate|formatRelative|formatDateTime)\(/.test(trimmed)) return false;
  if (/\b(routes|className|querySelector|console|aria-hidden|labelKey|descriptionKey)\b/.test(trimmed)) return false;

  const prop = trimmed.match(/\b([a-zA-Z-]+)=["'`]/)?.[1];
  if (prop && ignoredProps.has(prop)) return false;

  const visibleProp = /\b(title|description|label|header|placeholder|emptyTitle|emptyDescription|confirmLabel|cancelLabel|aria-label)=["'`][^"'`{]*[A-Za-z][^"'`]*/.test(trimmed);
  const visibleObject = /\b(title|description|label|header|placeholder|emptyTitle|emptyDescription|confirmLabel|cancelLabel):\s*["'`][^"'`{]*[A-Za-z][^"'`]*/.test(trimmed);
  // Text between a tag's ">" and the next "<". Skips arrow types ("=> Promise<void>")
  // and comparisons ("a >= b", "x > 100 || y < 50"), which are not JSX text.
  const jsxText = /(?<![=-])>(?!=)\s*[^<>{}`=]*[A-Za-z][^<>{}`=]*\s*<(?![=\s])/.test(trimmed);
  return visibleProp || visibleObject || jsxText;
}

const findings = [];
for (const root of roots) {
  for (const file of walk(root)) {
    const lines = readFileSync(file, "utf8").split(/\r?\n/);
    lines.forEach((line, index) => {
      if (isLikelyVisible(line)) {
        findings.push(`${relative(process.cwd(), file)}:${index + 1}: ${line.trim()}`);
      }
    });
  }
}

console.log(`i18n audit scanned ${roots.length} roots and found ${findings.length} candidate visible literals.`);
for (const finding of findings.slice(0, 200)) {
  console.log(finding);
}
if (findings.length > 200) {
  console.log(`... ${findings.length - 200} more candidates omitted`);
}
