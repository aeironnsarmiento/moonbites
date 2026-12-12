import { ChakraProvider } from "@chakra-ui/react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  answerConsentRequest,
  fetchConsentRequest,
  leaveTo,
} from "../../services/oauthConsent";
import { chakraTheme } from "../../styles/chakraTheme";
import { OAuthConsentPage } from "./OAuthConsentPage";

vi.mock("../../services/oauthConsent", () => ({
  answerConsentRequest: vi.fn(),
  fetchConsentRequest: vi.fn(),
  leaveTo: vi.fn(),
}));

const request = {
  client: { id: "c1", name: "Claude", uri: "", logo_uri: "" },
  redirect_uri: "https://claude.ai/api/mcp/auth_callback",
  user: { id: "u1", email: "admin@example.com" },
};

function renderPage(search = "?authorization_id=auth-1") {
  render(
    <ChakraProvider theme={chakraTheme}>
      <MemoryRouter initialEntries={[`/oauth/consent${search}`]}>
        <OAuthConsentPage />
      </MemoryRouter>
    </ChakraProvider>,
  );
}

describe("OAuthConsentPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(fetchConsentRequest).mockResolvedValue({ request });
  });
  afterEach(cleanup);

  it("names the app and where the browser goes before asking", async () => {
    renderPage();

    expect(
      await screen.findByRole("heading", { name: /allow claude to use moonbites/i }),
    ).toBeInTheDocument();
    expect(screen.getByText("claude.ai")).toBeInTheDocument();
    expect(answerConsentRequest).not.toHaveBeenCalled();
    expect(leaveTo).not.toHaveBeenCalled();
  });

  it.each([
    ["Allow", "approve"],
    ["Don't allow", "deny"],
  ])("%s sends the decision and follows the redirect", async (name, decision) => {
    vi.mocked(answerConsentRequest).mockResolvedValue("https://claude.ai/done");
    renderPage();

    fireEvent.click(await screen.findByRole("button", { name }));

    await waitFor(() =>
      expect(leaveTo).toHaveBeenCalledWith("https://claude.ai/done"),
    );
    expect(answerConsentRequest).toHaveBeenCalledWith("auth-1", decision);
  });

  it("goes straight back when access was approved before", async () => {
    vi.mocked(fetchConsentRequest).mockResolvedValue({
      redirectUrl: "https://claude.ai/done",
    });
    renderPage();

    await waitFor(() =>
      expect(leaveTo).toHaveBeenCalledWith("https://claude.ai/done"),
    );
  });

  it("explains an expired or missing request", async () => {
    vi.mocked(fetchConsentRequest).mockRejectedValue(new Error("gone"));
    renderPage();
    expect(await screen.findByText(/has expired/i)).toBeInTheDocument();
    cleanup();

    renderPage("");
    expect(screen.getByText(/has expired/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Allow" })).not.toBeInTheDocument();
  });
});
