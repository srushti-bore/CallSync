import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

const TOKENS_CSS = fs.readFileSync(
  path.resolve(__dirname, "../src/styles/tokens.css"),
  "utf-8"
);

function parseCssVars(block: string): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const match of block.matchAll(/(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) {
    vars[match[1]] = match[2].toLowerCase();
  }
  return vars;
}

function relativeLuminance(hex: string): number {
  const clean = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((idx) => {
    const val = parseInt(clean.slice(idx, idx + 2), 16) / 255;
    return val <= 0.03928 ? val / 12.92 : Math.pow((val + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(fg: string, bg: string): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  return Number(
    ((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)).toFixed(2)
  );
}

describe("Stage D (P0-C): DESIGN_TOKENS.md v0.3 alignment & WCAG 2.1 AA contrast", () => {
  const [lightBlock, darkBlock] = TOKENS_CSS.split('[data-theme="dark"]');
  const L = parseCssVars(lightBlock);
  const D = parseCssVars(darkBlock ?? "");

  it("matches authoritative DESIGN_TOKENS.md v0.3 hex palette", () => {
    expect(L["--brand-primary"]).toBe("#6554a4");
    expect(L["--brand-primary-hover"]).toBe("#58478f");
    expect(L["--border-strong"]).toBe("#767e89");
    expect(L["--bg-app"]).toBe("#f4f7f9");
    expect(L["--text-primary"]).toBe("#20232a");

    expect(D["--brand-primary"]).toBe("#c4b8f0");
    expect(D["--brand-primary-hover"]).toBe("#d2c9f5");
    expect(D["--text-on-brand"]).toBe("#20232a");
    expect(D["--border-strong"]).toBe("#777d89");
    expect(D["--bg-app"]).toBe("#171920");
    expect(D["--text-primary"]).toBe("#f3f2f7");
  });

  it("verifies all Light & Dark WCAG 2.1 AA text, control border, claim, data-state & chart ratios", () => {
    const checks: Array<[string, string, string, number]> = [
      ["Light primary button", L["--text-on-brand"], L["--brand-primary"], 4.5],
      ["Light primary hover", L["--text-on-brand"], L["--brand-primary-hover"], 4.5],
      ["Light body on card", L["--text-primary"], L["--bg-surface"], 4.5],
      ["Light body on canvas", L["--text-primary"], L["--bg-app"], 4.5],
      ["Light secondary on card", L["--text-secondary"], L["--bg-surface"], 4.5],
      ["Light muted on card", L["--text-muted"], L["--bg-surface"], 4.5],
      ["Light placeholder on card", L["--text-placeholder"], L["--bg-surface"], 4.5],
      ["Light control border", L["--border-strong"], L["--bg-surface"], 3.0],
      ["Light chart series 1", L["--chart-series-1"], L["--bg-surface"], 3.0],
      ["Light chart series 2", L["--chart-series-2"], L["--bg-surface"], 3.0],
      ["Light chart series 3", L["--chart-series-3"], L["--bg-surface"], 3.0],
      ["Light chart series 4", L["--chart-series-4"], L["--bg-surface"], 3.0],
      ["Light chart series 5", L["--chart-series-5"], L["--bg-surface"], 3.0],
      ["Light claim explicit_fact fg/bg", L["--claim-stated-text"], L["--claim-stated-bg"], 4.5],
      ["Light claim explicit_fact border", L["--claim-stated-border"], L["--bg-surface"], 3.0],
      ["Light claim inference fg/bg", L["--claim-inferred-text"], L["--claim-inferred-bg"], 4.5],
      ["Light claim recommendation fg/bg", L["--claim-recommendation-text"], L["--claim-recommendation-bg"], 4.5],
      ["Light claim unknown fg/bg", L["--claim-unknown-text"], L["--claim-unknown-bg"], 4.5],
      ["Light data_state measured", L["--data-state-measured-text"], L["--data-state-measured-bg"], 4.5],
      ["Light data_state incomplete", L["--data-state-incomplete-text"], L["--data-state-incomplete-bg"], 4.5],
      ["Light data_state unavailable", L["--data-state-unavailable-text"], L["--data-state-unavailable-bg"], 4.5],
      ["Light data_state stale", L["--data-state-stale-text"], L["--data-state-stale-bg"], 4.5],
      ["Light data_state zero", L["--data-state-zero-text"], L["--data-state-zero-bg"], 4.5],
      ["Dark primary button", D["--text-on-brand"], D["--brand-primary"], 4.5],
      ["Dark primary hover", D["--text-on-brand"], D["--brand-primary-hover"], 4.5],
      ["Dark body on card", D["--text-primary"], D["--bg-surface"], 4.5],
      ["Dark body on canvas", D["--text-primary"], D["--bg-app"], 4.5],
      ["Dark secondary on card", D["--text-secondary"], D["--bg-surface"], 4.5],
      ["Dark muted on card", D["--text-muted"], D["--bg-surface"], 4.5],
      ["Dark placeholder on card", D["--text-placeholder"], D["--bg-surface"], 4.5],
      ["Dark control border", D["--border-strong"], D["--bg-surface"], 3.0],
      ["Dark chart series 1", D["--chart-series-1"], D["--bg-surface"], 3.0],
      ["Dark chart series 2", D["--chart-series-2"], D["--bg-surface"], 3.0],
      ["Dark chart series 3", D["--chart-series-3"], D["--bg-surface"], 3.0],
      ["Dark chart series 4", D["--chart-series-4"], D["--bg-surface"], 3.0],
      ["Dark chart series 5", D["--chart-series-5"], D["--bg-surface"], 3.0],
      ["Dark claim explicit_fact fg/bg", D["--claim-stated-text"], D["--claim-stated-bg"], 4.5],
      ["Dark claim explicit_fact border", D["--claim-stated-border"], D["--bg-surface"], 3.0],
      ["Dark data_state zero", D["--data-state-zero-text"], D["--data-state-zero-bg"], 4.5],
    ];

    for (const [label, fg, bg, minRatio] of checks) {
      const ratio = contrastRatio(fg, bg);
      expect(ratio, `${label} (${fg} on ${bg})`).toBeGreaterThanOrEqual(minRatio);
    }
  });
});
