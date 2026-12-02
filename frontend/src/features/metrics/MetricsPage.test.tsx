import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/hooks", () => ({
  useRefreshAll: () => vi.fn(),
  useApi: (path: string) =>
    path === "/dimensions"
      ? { data: [], isLoading: false, refetch: vi.fn() }
      : {
          data: {
            items: [
              {
                id: "1",
                code: "collection_rate",
                name: "回款率",
                type: "atomic",
                sql_template: "select 1",
                certification: "draft",
                current_version: 1,
                dimensions: [],
                source_tables: [],
              },
            ],
            total: 1,
          },
          isLoading: false,
          refetch: vi.fn(),
        },
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
}));

vi.mock("../auth/authStore", () => ({
  useAuthStore: (selector: (state: unknown) => unknown) =>
    selector({
      accessToken: "token",
      user: { roles: ["admin"], permissions: ["metric:write"] },
    }),
}));

import { MetricsPage } from "./MetricsPage";

describe("MetricsPage", () => {
  it("renders metric rows", () => {
    render(<MetricsPage />);
    expect(screen.getByText("回款率")).toBeInTheDocument();
  });
});
