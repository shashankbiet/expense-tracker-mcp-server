import { createClient } from "@supabase/supabase-js";

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

const el = (id) => document.getElementById(id);

function showError(message) {
  el("error").textContent = message;
  el("error").hidden = false;
}

if (!supabaseUrl || !supabaseAnonKey) {
  showError("The consent page is missing its Supabase configuration.");
  throw new Error("VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY are required");
}

const supabase = createClient(supabaseUrl, supabaseAnonKey);
const params = new URLSearchParams(window.location.search);
const authorizationId = params.get("authorization_id");

function show(id) {
  el(id).hidden = false;
}

async function loadConsent() {
  if (!authorizationId) {
    showError(
      "Missing authorization_id. Start the sign-in again from your MCP client.",
    );
    return;
  }

  const { data, error } = await supabase.auth.oauth.getAuthorizationDetails(
    authorizationId,
  );
  if (error || !data) {
    showError(
      `Could not load the authorization request: ${error?.message ?? "unknown error"}`,
    );
    return;
  }

  el("client-name").textContent =
    data.client?.name ?? "An unknown application";
  el("redirect-uri").textContent =
    data.redirect_uri ?? data.client?.redirect_uris?.[0] ?? "unknown";
  show("consent");
}

async function init() {
  const { data: sessionData } = await supabase.auth.getSession();
  if (sessionData.session) {
    await loadConsent();
  } else {
    show("login-form");
  }
}

el("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const { error } = await supabase.auth.signInWithPassword({
    email: el("email").value,
    password: el("password").value,
  });
  if (error) {
    showError(error.message);
    return;
  }
  el("login-form").hidden = true;
  el("error").hidden = true;
  await loadConsent();
});

el("approve").addEventListener("click", async () => {
  const { data, error } =
    await supabase.auth.oauth.approveAuthorization(authorizationId);
  if (error || !data?.redirect_url) {
    showError(
      `Approval failed: ${error?.message ?? "no redirect URL returned"}`,
    );
    return;
  }
  window.location.href = data.redirect_url;
});

el("deny").addEventListener("click", async () => {
  const { data, error } =
    await supabase.auth.oauth.denyAuthorization(authorizationId);
  if (error || !data?.redirect_url) {
    showError(
      `Denial failed: ${error?.message ?? "no redirect URL returned"}`,
    );
    return;
  }
  window.location.href = data.redirect_url;
});

init();
