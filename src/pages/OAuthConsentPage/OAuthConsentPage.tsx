import {
  Button,
  ButtonGroup,
  Card,
  CardBody,
  Heading,
  ListItem,
  Spinner,
  Stack,
  Text,
  UnorderedList,
} from "@chakra-ui/react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { StatusBanner } from "../../components/StatusBanner/StatusBanner";
import {
  answerConsentRequest,
  fetchConsentRequest,
  leaveTo,
  type ConsentRequest,
} from "../../services/oauthConsent";

const EXPIRED_MESSAGE =
  "This request has expired or was already used. Connect again from Claude.";

function getHost(url: string) {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

export function OAuthConsentPage() {
  const [searchParams] = useSearchParams();
  const authorizationId = searchParams.get("authorization_id");
  const [request, setRequest] = useState<ConsentRequest | null>(null);
  const [error, setError] = useState(authorizationId ? "" : EXPIRED_MESSAGE);
  const [decision, setDecision] = useState<"approve" | "deny" | null>(null);

  useEffect(() => {
    if (!authorizationId) {
      return;
    }

    let active = true;
    fetchConsentRequest(authorizationId)
      .then((result) => {
        if (!active) {
          return;
        }
        if ("redirectUrl" in result) {
          leaveTo(result.redirectUrl);
        } else {
          setRequest(result.request);
        }
      })
      .catch(() => {
        if (active) {
          setError(EXPIRED_MESSAGE);
        }
      });

    return () => {
      active = false;
    };
  }, [authorizationId]);

  const answer = async (nextDecision: "approve" | "deny") => {
    if (!authorizationId) {
      return;
    }

    setError("");
    setDecision(nextDecision);

    try {
      leaveTo(await answerConsentRequest(authorizationId, nextDecision));
    } catch {
      setError("That didn't go through. Try again, or connect again from Claude.");
      setDecision(null);
    }
  };

  return (
    <Stack align="center" py={12}>
      <Card w="100%" maxW="460px">
        <CardBody>
          <Stack spacing={5}>
            {request ? (
              <>
                <Heading size="lg">
                  Allow {request.client.name} to use Moonbites?
                </Heading>
                <Stack spacing={2} color="gray.700">
                  <Text>It will act as you, with your admin access, to:</Text>
                  <UnorderedList spacing={1} pl={2}>
                    <ListItem>read every saved recipe</ListItem>
                    <ListItem>add recipes and change saved ones</ListItem>
                  </UnorderedList>
                </Stack>
                <Text color="gray.600" fontSize="sm">
                  Signed in as {request.user.email}. Either choice sends you to{" "}
                  <strong>{getHost(request.redirect_uri)}</strong>. Only allow
                  this if you just started connecting from there.
                </Text>
              </>
            ) : (
              <Heading size="lg">Connect to Moonbites</Heading>
            )}

            <StatusBanner error={error} />

            {request ? (
              <ButtonGroup>
                <Button
                  colorScheme="brand"
                  onClick={() => void answer("approve")}
                  isLoading={decision === "approve"}
                  isDisabled={decision !== null}
                >
                  Allow
                </Button>
                <Button
                  variant="outline"
                  onClick={() => void answer("deny")}
                  isLoading={decision === "deny"}
                  isDisabled={decision !== null}
                >
                  Don't allow
                </Button>
              </ButtonGroup>
            ) : error ? null : (
              <Spinner color="brand.600" aria-label="Loading request" />
            )}
          </Stack>
        </CardBody>
      </Card>
    </Stack>
  );
}
