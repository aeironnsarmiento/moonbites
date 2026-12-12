import type { OAuthAuthorizationDetails } from "@supabase/supabase-js";

import { getSupabaseClient } from "./supabaseClient";

export type ConsentRequest = Pick<
  OAuthAuthorizationDetails,
  "client" | "redirect_uri" | "user"
>;

// Already-approved apps skip the question and come back as a redirect.
export type ConsentResult = { request: ConsentRequest } | { redirectUrl: string };

function getOAuthApi() {
  const supabase = getSupabaseClient();
  if (!supabase) {
    throw new Error("Supabase Auth is not configured.");
  }

  return supabase.auth.oauth;
}

export async function fetchConsentRequest(
  authorizationId: string,
): Promise<ConsentResult> {
  const { data, error } =
    await getOAuthApi().getAuthorizationDetails(authorizationId);
  if (error) {
    throw error;
  }

  return "redirect_url" in data
    ? { redirectUrl: data.redirect_url }
    : { request: data };
}

/** Records the decision and returns where to send the browser next. */
export async function answerConsentRequest(
  authorizationId: string,
  decision: "approve" | "deny",
): Promise<string> {
  const oauth = getOAuthApi();
  const options = { skipBrowserRedirect: true };
  const { data, error } =
    decision === "approve"
      ? await oauth.approveAuthorization(authorizationId, options)
      : await oauth.denyAuthorization(authorizationId, options);
  if (error) {
    throw error;
  }

  return data.redirect_url;
}

export function leaveTo(url: string) {
  window.location.assign(url);
}
