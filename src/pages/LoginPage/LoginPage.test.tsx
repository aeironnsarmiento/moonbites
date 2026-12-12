import { ChakraProvider } from "@chakra-ui/react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";

import { chakraTheme } from "../../styles/chakraTheme";
import { LoginPage } from "./LoginPage";

const signInWithGoogle = vi.fn(() => Promise.resolve());

vi.mock("../../hooks/useAuth", () => ({
  useAuth: () => ({ isAdmin: false, isLoading: false, signInWithGoogle }),
}));

afterEach(cleanup);

it("returns to the full original address, query included", () => {
  const from = { pathname: "/oauth/consent", search: "?authorization_id=auth-1" };
  render(
    <ChakraProvider theme={chakraTheme}>
      <MemoryRouter initialEntries={[{ pathname: "/login", state: { from } }]}>
        <LoginPage />
      </MemoryRouter>
    </ChakraProvider>,
  );

  fireEvent.click(screen.getByRole("button", { name: /continue with google/i }));

  expect(signInWithGoogle).toHaveBeenCalledWith(
    "/oauth/consent?authorization_id=auth-1",
  );
});
