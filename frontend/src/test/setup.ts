import "@testing-library/jest-dom/vitest";

// Node 25+ ships an experimental global localStorage that has no methods unless
// --localstorage-file is set, and it shadows jsdom's. Swap in an in-memory
// Storage so tests behave the same on every Node version.
function installMemoryStorage(name: "localStorage" | "sessionStorage") {
  const current = (globalThis as Record<string, unknown>)[name] as Storage | undefined;
  if (typeof current?.clear === "function" && typeof current?.getItem === "function") {
    return;
  }

  const entries = new Map<string, string>();
  const storage: Storage = {
    get length() {
      return entries.size;
    },
    clear: () => entries.clear(),
    getItem: (key) => entries.get(String(key)) ?? null,
    key: (index) => Array.from(entries.keys())[index] ?? null,
    removeItem: (key) => {
      entries.delete(String(key));
    },
    setItem: (key, value) => {
      entries.set(String(key), String(value));
    },
  };

  Object.defineProperty(globalThis, name, { configurable: true, value: storage });
  if (typeof window !== "undefined" && window !== globalThis) {
    Object.defineProperty(window, name, { configurable: true, value: storage });
  }
}

installMemoryStorage("localStorage");
installMemoryStorage("sessionStorage");
