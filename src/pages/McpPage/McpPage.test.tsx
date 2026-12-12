import { ChakraProvider } from "@chakra-ui/react";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { chakraTheme } from "../../styles/chakraTheme";
import { McpPage } from "./McpPage";
import { MCP_SERVER_URL, MCP_TOOL_GROUPS } from "./mcpTools";

function renderPage() {
  render(
    <ChakraProvider theme={chakraTheme}>
      <McpPage />
    </ChakraProvider>,
  );
}

afterEach(cleanup);

describe("McpPage", () => {
  it("lists every MCP tool", () => {
    renderPage();

    for (const tool of MCP_TOOL_GROUPS.flatMap((group) => group.tools)) {
      expect(screen.getByText(tool.name)).toBeInTheDocument();
    }
  });

  it("shows the server address with a copy button", () => {
    renderPage();

    expect(screen.getByLabelText("server address")).toHaveTextContent(
      MCP_SERVER_URL,
    );
    expect(
      screen.getByRole("button", { name: "Copy server address" }),
    ).toBeInTheDocument();
  });

  it("flags which tool groups write to the cookbook", () => {
    renderPage();

    const writeGroups = MCP_TOOL_GROUPS.filter((group) => group.writes).length;
    expect(screen.getAllByText("Writes")).toHaveLength(writeGroups);
  });
});
