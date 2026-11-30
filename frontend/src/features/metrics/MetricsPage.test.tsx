import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/hooks", () => ({
  useApi: () => ({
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
        },
      ],
      total: 1,
    },
    isLoading: false,
    refetch: vi.fn(),
  }),
  apiPost: vi.fn(),
}));

vi.mock("../auth/authStore", () => ({
  useAuthStore: () => "token",
}));

import { MetricsPage } from "./MetricsPage";

describe("MetricsPage", () => {
  it("renders metric rows", () => {
    render(<MetricsPage />);
    expect(screen.getByText("回款率")).toBeInTheDocument();
  });
});
