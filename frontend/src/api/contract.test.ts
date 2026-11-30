import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import type { paths } from "./generated";

describe("generated API contract", () => {
  it("exposes auth login in OpenAPI", () => {
    const document = JSON.parse(
      readFileSync(resolve(process.cwd(), "../openapi.json"), "utf8"),
    ) as { paths: Record<string, Record<string, unknown>> };

    expect(document.paths["/api/v1/auth/login"]?.post).toBeDefined();
  });

  it("exposes a typed auth login operation", () => {
    const operation: paths["/api/v1/auth/login"]["post"] | null = null;
    expect(operation).toBeNull();
  });
});
