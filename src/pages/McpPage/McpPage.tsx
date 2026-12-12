import {
  Badge,
  Box,
  Button,
  Card,
  CardBody,
  Code,
  Heading,
  ListItem,
  OrderedList,
  SimpleGrid,
  Stack,
  Text,
  UnorderedList,
  useClipboard,
} from "@chakra-ui/react";

import {
  MCP_CALLBACK_URL,
  MCP_CONSENT_PATH,
  MCP_DESKTOP_CONFIG,
  MCP_INSTALL_COMMAND,
  MCP_REGISTER_COMMAND,
  MCP_SERVER_URL,
  MCP_TOOL_GROUPS,
} from "./mcpTools";
import "./McpPage.scss";

function CopyBlock({ label, value }: { label: string; value: string }) {
  const { hasCopied, onCopy } = useClipboard(value);

  return (
    <Box className="mcpPage__codeBlock">
      <Box as="pre" className="mcpPage__code" aria-label={label}>
        {value}
      </Box>
      <Button
        size="xs"
        variant="ghost"
        className="mcpPage__copyButton"
        onClick={onCopy}
        aria-label={`Copy ${label}`}
      >
        {hasCopied ? "Copied" : "Copy"}
      </Button>
    </Box>
  );
}

export function McpPage() {
  return (
    <Stack spacing={8} className="mcpPage">
      <Stack spacing={2}>
        <Text color="brand.600" fontWeight="700" fontSize="sm">
          Claude MCP
        </Text>
        <Heading size="xl">Use Moonbites with Claude</Heading>
        <Text color="gray.700" maxW="70ch">
          The Moonbites MCP server lets Claude browse, analyze, and add to this
          cookbook from a chat: ask what you can make with what's in the fridge,
          or paste a link and have it saved.
        </Text>
      </Stack>

      <Card>
        <CardBody>
          <Stack spacing={3}>
            <Heading size="md">How it works</Heading>
            <UnorderedList spacing={2} color="gray.700">
              <ListItem>
                It runs on this website, so it works from Claude on your phone,
                on the web, and on any computer.
              </ListItem>
              <ListItem>
                You sign in with your Moonbites Google account. Every request is
                checked against the admin list, so nobody else can use it.
              </ListItem>
              <ListItem>
                It reuses the backend's own code, so imports dedupe, store
                thumbnails, and clean up recipes exactly like Create Recipe.
              </ListItem>
              <ListItem>
                Changes are saved to the live cookbook right away. Claude asks
                before adding or changing a recipe unless you told it to.
              </ListItem>
            </UnorderedList>
          </Stack>
        </CardBody>
      </Card>

      <Stack spacing={4}>
        <Heading size="lg">Connect Claude</Heading>
        <OrderedList spacing={5} className="mcpPage__steps">
          <ListItem>
            <Stack spacing={2}>
              <Text>
                In Claude on the web, open Settings, then Connectors. Choose Add,
                then Add custom connector, and paste this address:
              </Text>
              <CopyBlock label="server address" value={MCP_SERVER_URL} />
            </Stack>
          </ListItem>
          <ListItem>
            <Text>
              Under OAuth client, choose your own OAuth client and paste the
              client ID from Supabase (see below). Leave the secret blank.
            </Text>
          </ListItem>
          <ListItem>
            <Text>
              Connect, sign in with Google if asked, and choose Allow. It then
              shows up in Claude everywhere you use that account.
            </Text>
          </ListItem>
        </OrderedList>
      </Stack>

      <Stack spacing={4}>
        <Heading size="lg">One-time Supabase setup</Heading>
        <Text color="gray.700" maxW="70ch">
          Supabase handles the sign-in. Do this once, before connecting Claude
          the first time.
        </Text>
        <OrderedList spacing={5} className="mcpPage__steps">
          <ListItem>
            <Stack spacing={2}>
              <Text>
                In Authentication, then OAuth Server, turn the server on and set
                the authorization path. Leave dynamic client registration off so
                other apps can't sign themselves up.
              </Text>
              <CopyBlock label="authorization path" value={MCP_CONSENT_PATH} />
            </Stack>
          </ListItem>
          <ListItem>
            <Stack spacing={2}>
              <Text>
                In Authentication, then OAuth Apps, add a client named Claude.
                Choose the Public type and use this redirect URI:
              </Text>
              <CopyBlock label="redirect URI" value={MCP_CALLBACK_URL} />
            </Stack>
          </ListItem>
          <ListItem>
            <Text>Copy the client ID it gives you. That's the one Claude needs.</Text>
          </ListItem>
        </OrderedList>
      </Stack>

      <Stack spacing={4}>
        <Heading size="lg">What Claude can do</Heading>
        <SimpleGrid columns={{ base: 1, md: 2 }} spacing={6}>
          {MCP_TOOL_GROUPS.map((group) => (
            <Card key={group.title}>
              <CardBody>
                <Stack spacing={4}>
                  <Stack spacing={1}>
                    <Stack direction="row" align="center" spacing={2}>
                      <Heading size="md">{group.title}</Heading>
                      <Badge colorScheme={group.writes ? "orange" : "green"}>
                        {group.writes ? "Writes" : "Read only"}
                      </Badge>
                    </Stack>
                    <Text color="gray.700" fontSize="sm">
                      {group.description}
                    </Text>
                  </Stack>
                  <Stack spacing={4} as="dl">
                    {group.tools.map((tool) => (
                      <Box key={tool.name}>
                        <Code as="dt" className="mcpPage__toolName">
                          {tool.name}
                        </Code>
                        <Text as="dd" mt={1}>
                          {tool.summary}
                        </Text>
                        <Text as="dd" mt={1} color="gray.600" fontSize="sm">
                          Try: "{tool.example}"
                        </Text>
                      </Box>
                    ))}
                  </Stack>
                </Stack>
              </CardBody>
            </Card>
          ))}
        </SimpleGrid>
      </Stack>

      <Card>
        <CardBody>
          <Stack spacing={3}>
            <Heading size="md">Limits</Heading>
            <UnorderedList spacing={2} color="gray.700">
              <ListItem>
                Instagram Reels import from Create Recipe only, since they go
                through the paid Apify job queue.
              </ListItem>
              <ListItem>
                Claude can't delete recipes or edit a recipe's main ingredient
                and instruction text, only its extra versions. Do those on the
                recipe page.
              </ListItem>
              <ListItem>
                If a site blocks the import, copy the recipe text from the page
                and give it to Claude with the link.
              </ListItem>
            </UnorderedList>
          </Stack>
        </CardBody>
      </Card>

      <Stack spacing={4}>
        <Heading size="lg">Run it on your computer instead</Heading>
        <Text color="gray.700" maxW="70ch">
          Useful for trying out code changes. This version skips the sign-in and
          uses the service-role key in <Code>backend/.env</Code>, so only set it
          up on a machine you trust.
        </Text>
        <OrderedList spacing={5} className="mcpPage__steps">
          <ListItem>
            <Stack spacing={2}>
              <Text>From the repo root, install the backend packages:</Text>
              <CopyBlock label="install command" value={MCP_INSTALL_COMMAND} />
            </Stack>
          </ListItem>
          <ListItem>
            <Stack spacing={2}>
              <Text>Register it with Claude Code for all your projects:</Text>
              <CopyBlock label="register command" value={MCP_REGISTER_COMMAND} />
            </Stack>
          </ListItem>
          <ListItem>
            <Stack spacing={2}>
              <Text>
                For the Claude desktop chat app, add this to{" "}
                <Code>claude_desktop_config.json</Code> with your repo path:
              </Text>
              <CopyBlock label="Claude Desktop config" value={MCP_DESKTOP_CONFIG} />
            </Stack>
          </ListItem>
        </OrderedList>
      </Stack>
    </Stack>
  );
}
