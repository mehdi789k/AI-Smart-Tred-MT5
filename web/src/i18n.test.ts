import { describe, expect, it } from "vitest";
import { en, fa } from "./i18n";

const sources = import.meta.glob("./**/*.{ts,tsx}", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

describe("i18n catalog", () => {
  it("has every t() key in both locales", () => {
    const keys = new Set<string>();
    for (const source of Object.values(sources)) {
      for (const match of source.matchAll(/\bt\("([^"]+)"/g)) keys.add(match[1]);
    }

    expect([...keys].filter((key) => !(key in fa))).toEqual([]);
    expect([...keys].filter((key) => !(key in en))).toEqual([]);
  });

  it("keeps the fa/en catalogs aligned", () => {
    expect(Object.keys(fa).sort()).toEqual(Object.keys(en).sort());
  });
});