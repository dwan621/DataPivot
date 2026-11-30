import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { LoginPage } from "./LoginPage";

describe("LoginPage", () => {
  it("submits username and password", async () => {
    const onSubmit = vi.fn();
    render(
      <MemoryRouter>
        <LoginPage onSubmit={onSubmit} />
      </MemoryRouter>,
    );

    await userEvent.type(screen.getByLabelText("用户名"), "ops");
    await userEvent.type(screen.getByLabelText("密码"), "DataPivot@2026");
    await userEvent.click(screen.getByRole("button", { name: /登\s*录/ }));

    expect(onSubmit).toHaveBeenCalledWith({
      username: "ops",
      password: "DataPivot@2026",
    });
  });
});
