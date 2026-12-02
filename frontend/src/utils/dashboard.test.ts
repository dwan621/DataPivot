import { describe, expect, it } from "vitest";

import { formatCard } from "./dashboard";

describe("formatCard", () => {
  it("does not double-scale collection rate", () => {
    expect(formatCard("collection_rate", 94.734336)).toBe("94.7%");
  });

  it("formats gross margin from a ratio", () => {
    expect(formatCard("gross_margin", -0.040188)).toBe("-4.0%");
  });

  it("formats amounts in ten-thousands", () => {
    expect(formatCard("contract_amount", 10_342_628.55)).toBe("¥ 1,034.3 万");
  });

  it("formats counts and empty values", () => {
    expect(formatCard("in_progress_count", 1)).toBe("1 个");
    expect(formatCard("contract_amount", null)).toBe("—");
  });
});
