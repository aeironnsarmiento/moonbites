// Mirrors the tools registered in backend/app/mcp_server/server.py.
// backend/tests/mcp/test_docs_page_sync.py fails if the two drift apart.

export type McpTool = {
  name: string;
  summary: string;
  example: string;
};

export type McpToolGroup = {
  title: string;
  description: string;
  writes: boolean;
  tools: McpTool[];
};

export const MCP_TOOL_GROUPS: McpToolGroup[] = [
  {
    title: "Browse",
    description: "Read the collection the way the app shows it, edits included.",
    writes: false,
    tools: [
      {
        name: "list_recipes",
        summary: "Paged summaries with search, cuisine, favorites, and sort.",
        example: "Show my 10 most-cooked recipes.",
      },
      {
        name: "get_recipe",
        summary: "One recipe in full: ingredients, sections, steps, nutrition, sources.",
        example: "Pull up the bulgogi recipe and halve it for two.",
      },
      {
        name: "list_cuisines",
        summary: "Cuisine labels with recipe counts.",
        example: "Which cuisines do I have the most of?",
      },
      {
        name: "export_recipes",
        summary: "Every recipe in one call, as summaries or in full.",
        example: "Read all my recipes and build a grocery-friendly meal plan.",
      },
    ],
  },
  {
    title: "Analyze",
    description: "Collection-wide answers without paging through the list.",
    writes: false,
    tools: [
      {
        name: "collection_stats",
        summary: "Totals, most cooked, untried favorites, cuisine and source mix, adds per month.",
        example: "What have I saved but never cooked?",
      },
      {
        name: "find_recipes_by_ingredients",
        summary: "Recipes that use given ingredients (whole word, plural-tolerant).",
        example: "What can I make with chicken thighs, lemon, and rice?",
      },
    ],
  },
  {
    title: "Add",
    description: "Same pipeline as Create Recipe: dedupe, thumbnails, cleanup.",
    writes: true,
    tools: [
      {
        name: "import_recipe_from_url",
        summary:
          "Import from a blog, YouTube, or TikTok URL. Supports a dry run and pasted page text for blocked sites.",
        example: "Save this recipe: https://example.com/miso-salmon",
      },
      {
        name: "add_recipe",
        summary: "Save a recipe that has no URL: family recipes, cookbooks, ones you write with Claude.",
        example: "Add my mom's adobo: here's how she makes it…",
      },
    ],
  },
  {
    title: "Update",
    description: "Small changes to a saved recipe.",
    writes: true,
    tools: [
      {
        name: "set_favorite",
        summary: "Mark or unmark a favorite.",
        example: "Favorite the banana bread.",
      },
      {
        name: "log_cooked",
        summary: "Add one to times cooked, or undo a mistaken log.",
        example: "I made the salmon bowls tonight.",
      },
      {
        name: "set_servings",
        summary: "Set the default servings the app scales to.",
        example: "Default the chili to 6 servings.",
      },
      {
        name: "update_recipe_details",
        summary: "Change title, yield, image, fallback video, or cuisine.",
        example: "Rename the tomato egg recipe to Cà Chua Trứng.",
      },
      {
        name: "set_recipe_variant",
        summary:
          "Add, change, or remove a version of a recipe that the page lets you switch to.",
        example: "Make a Cinnamon version of the banana bread next to Classic.",
      },
    ],
  },
];

// Must match the `resource` the backend advertises (PUBLIC_SITE_URL + /api/mcp).
export const MCP_SERVER_URL = "https://moonbites-blue.vercel.app/api/mcp";

export const MCP_CALLBACK_URL = "https://claude.ai/api/mcp/auth_callback";

export const MCP_CONSENT_PATH = "/oauth/consent";

export const MCP_INSTALL_COMMAND =
  ".venv/bin/pip install -r backend/requirements.txt";

export const MCP_REGISTER_COMMAND =
  'claude mcp add --scope user moonbites -e PYTHONPATH="$PWD" -- "$PWD/.venv/bin/python" -m backend.moonbites_mcp';

export const MCP_DESKTOP_CONFIG = `{
  "mcpServers": {
    "moonbites": {
      "command": "/path/to/moonbites/.venv/bin/python",
      "args": ["-m", "backend.moonbites_mcp"],
      "env": { "PYTHONPATH": "/path/to/moonbites" }
    }
  }
}`;
