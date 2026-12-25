# expense-tracker-mcp-server

A remote [MCP](https://modelcontextprotocol.io) server, built with [FastMCP](https://github.com/PrefectHQ/fastmcp), that lets Claude manage a personal expense tracker. Each user only sees their own expenses.

## Table of contents

1. [Architecture](#1-architecture)
2. [Repository layout](#2-repository-layout)
3. [Setup guide](#3-setup-guide)
   - [Step 1: Supabase database](#step-1-supabase-database)
   - [Step 2: Supabase Auth and OAuth Server](#step-2-supabase-auth-and-oauth-server)
   - [Step 3: Consent page on Vercel](#step-3-consent-page-on-vercel)
   - [Step 4: MCP server on FastMCP Cloud](#step-4-mcp-server-on-fastmcp-cloud)
   - [Step 5: Connect Claude](#step-5-connect-claude)
   - [Step 6: Verify](#step-6-verify)
4. [Environment variables](#4-environment-variables)
5. [Local development](#5-local-development)
6. [Container deployment](#6-container-deployment)
7. [MCP tools](#7-mcp-tools)
8. [Mutation confirmation workflow](#8-mutation-confirmation-workflow)
9. [Troubleshooting](#9-troubleshooting)

## 1. Architecture

| Component | Hosted on | Responsibility |
| --- | --- | --- |
| MCP server (this repo, `main.py`) | FastMCP Cloud | Exposes tools, validates Supabase access tokens, queries the database |
| Consent page (`consent/`) | Vercel | Sign-in and approve/deny screen for OAuth requests |
| Auth and database | Supabase | OAuth server, user accounts, `categories` and `expenses` tables |
| Client | Claude | Connects to the MCP server as a custom connector |

```text
Claude
  -> MCP server /mcp (401, advertises OAuth metadata)
  -> Supabase OAuth Server (dynamic client registration, authorize)
  -> Vercel consent page  ?authorization_id=...
  -> user signs in and approves
  -> Supabase issues an access token (JWT) to Claude
  -> Claude calls /mcp with  Authorization: Bearer <token>
  -> server validates the JWT and reads the user UID from the `sub` claim
  -> server queries Supabase with the service-role key, filtered by that UID
```

Why a consent page is required: Supabase's OAuth Server delegates the "allow this app to access your account?" screen to an application you host. Without it Claude never receives a token, and the server never learns the user UID.

Security model:

- The server connects to Supabase with the **service-role key**, which bypasses Row Level Security. Isolation between users is enforced by the server filtering every query by the authenticated `sub` claim ([app/auth.py](app/auth.py)).
- RLS is still enabled so that the public publishable key cannot read or modify data directly.
- The consent page only uses the **publishable (anon) key**, which is public by design.

## 2. Repository layout

```text
main.py                  MCP server entry point
app/                     Auth, config, services, tools, Supabase repositories
consent/                 Vite app for the OAuth consent page (deploy to Vercel)
supabase/queries.sql     Schema, indexes, RLS policies and grants (run once)
supabase/sample-data.sql Optional sample categories and expenses
tests/                   Unit tests
```

## 3. Setup guide

### Step 1: Supabase database

1. Create a Supabase project.
2. Open **SQL Editor** and run all of [supabase/queries.sql](supabase/queries.sql) once. It creates:
   - `categories` (global, shared list) and `expenses` (per user, `user_id` is the Supabase user UID as text)
   - indexes
   - RLS on both tables: authenticated users can read categories and manage only their own expenses
   - grants for the `authenticated` and `service_role` roles
3. Optional sample data:
   1. Create a user (see Step 2) and copy their UUID from **Authentication > Users**.
   2. Replace every `<USER_UID>` in [supabase/sample-data.sql](supabase/sample-data.sql).
   3. Run it in the SQL Editor.

### Step 2: Supabase Auth and OAuth Server

1. **Create a user.** The consent page only supports signing in, not sign-up. In **Authentication > Users** choose **Add user > Create new user**, enter email and password, and enable **Auto Confirm User**.
2. **Check the JWT signing algorithm.** In **Project Settings > JWT Keys** the current key should be asymmetric. `ECC (P-256)` means ES256, which is the default the server expects. If it is RSA (RS256), pass `algorithm="RS256"` to `SupabaseProvider` in [app/auth.py](app/auth.py). Legacy HS256 is not supported; migrate to an asymmetric signing key.
3. **Enable the OAuth Server.** In **Authentication > OAuth Server**:
   - Enable the OAuth Server.
   - Enable **Allow Dynamic OAuth Apps** (dynamic client registration). Claude registers itself through this. It exposes a public registration endpoint, so always check the client name and redirect URI on the consent screen before approving, and prune unknown apps in the OAuth apps list.
   - Set **Site URL** to the Vercel origin from Step 3, for example `https://expense-tracker-mcp-server.vercel.app`.
   - Set **Authorization Path** to the consent page route, `/`.
4. Collect these values for later steps (**Project Settings > API Keys**):
   - Project URL: `https://<project-ref>.supabase.co`
   - Publishable key (`sb_publishable_...`, or the legacy `anon` key): used by the consent page
   - Secret / `service_role` key: used by the MCP server only

### Step 3: Consent page on Vercel

The page in [consent/](consent) reads `authorization_id` from the URL, signs the user in, shows the requesting client name and redirect URI, and calls Supabase `approveAuthorization` / `denyAuthorization`.

1. Import this repository into Vercel.
2. Project settings:

   | Setting | Value |
   | --- | --- |
   | Root Directory | `consent` |
   | Framework Preset | Vite (or Other) |
   | Install Command | `npm install` |
   | Build Command | `npm run build` |
   | Output Directory | `dist` |

3. Add environment variables (Production, Preview and Development as needed):

   ```env
   VITE_SUPABASE_URL=https://<project-ref>.supabase.co
   VITE_SUPABASE_ANON_KEY=sb_publishable_...
   ```

   `VITE_` variables are embedded in the public browser bundle at build time. They are not secret. **Never use the service-role or `sb_secret_` key here.** Redeploy after changing them.
4. Deploy, then open the Vercel URL. You should see the sign-in form. Opening the page directly (without `authorization_id`) is only a deployment check; after signing in it reports `Missing authorization_id`, which is expected. The real flow starts from Claude.
5. Set the Supabase **Site URL** to this origin (Step 2.3).

### Step 4: MCP server on FastMCP Cloud

1. Create a FastMCP Cloud project from this repository, entry point `main.py`.
2. Set environment variables:

   ```env
   ENABLE_AUTH=true
   SUPABASE_URL=https://<project-ref>.supabase.co
   SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
   FASTMCP_SERVER_BASE_URL=https://<your-project>.fastmcp.app
   ```

   `FASTMCP_SERVER_BASE_URL` is the public origin **without** `/mcp` and must match the real URL exactly.
3. **Disable FastMCP Gateway Authentication** in the project's authentication settings and save. When it is enabled, Claude is redirected to FastMCP's own sign-in (Horizon / WorkOS) instead of Supabase, the Vercel consent page is never reached and the server never receives a Supabase token. Leave *Delegated Authentication* unconfigured.
4. Redeploy. Verify that `https://<your-project>.fastmcp.app/oauth2/authorize` no longer redirects to `horizon.prefect.io`.

The MCP endpoint is `https://<your-project>.fastmcp.app/mcp`.

### Step 5: Connect Claude

1. In Claude, open **Settings > Connectors > Add custom connector**.
2. Enter the server URL `https://<your-project>.fastmcp.app/mcp` and a name.
3. Sign-in method: **OAuth**. Use automatic/dynamic client registration and leave Client ID and Client secret empty. Do not enter Supabase keys there.
4. Confirm Claude's "One last check" screen, sign in on the Vercel page, review the client name and redirect URI, and select **Approve**.

### Step 6: Verify

Start a new conversation with the connector enabled and test in this order:

1. `List my categories using the Expense Tracker MCP.`
2. `List my expenses.` Results must belong to the signed-in user.
3. `Preview adding an expense of 500 for food called Lunch.` Then confirm it. Mutations use the two-step workflow below.

## 4. Environment variables

MCP server (FastMCP Cloud or local `.env`):

| Variable | Required | Description |
| --- | --- | --- |
| `SUPABASE_URL` | Yes | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes | Server-side secret key. Never expose it |
| `ENABLE_AUTH` | No (default `true`) | Set `false` only for local testing |
| `FASTMCP_SERVER_BASE_URL` | When auth is enabled | Public server origin, no `/mcp` |
| `LOCAL_USER_ID` | When auth is disabled | UUID of an existing Supabase user |
| `CONFIRMATION_TTL_SECONDS` | No (default `300`) | Lifetime of a pending confirmation |
| `MAX_LIST_LIMIT` | No (default `200`) | Maximum rows returned by list tools |
| `MCP_TRANSPORT` | No (default `http`) | Use `stdio` only for a local stdio process |
| `MCP_HOST` | No (default `0.0.0.0`) | Bind host |
| `MCP_PORT` | No (default `8000`) | Bind port. `PORT` is also supported; `MCP_PORT` wins |
| `MCP_PATH` | No (default `/mcp`) | MCP endpoint path |

Consent page (Vercel, see [consent/.env.example](consent/.env.example)):

| Variable | Description |
| --- | --- |
| `VITE_SUPABASE_URL` | Supabase project URL |
| `VITE_SUPABASE_ANON_KEY` | Publishable (or legacy anon) key |

## 5. Local development

Run the server with the MCP Inspector:

```bash
uv run fastmcp dev inspector main.py
```

Run the server directly (Streamable HTTP at `http://localhost:8000/mcp`):

```bash
uv run python main.py
```

For local testing without OAuth, set `ENABLE_AUTH=false` and `LOCAL_USER_ID` to the UUID of an existing Supabase user. Keep `ENABLE_AUTH=true` for any public deployment.

Install in Claude Desktop as a local server:

```bash
uv run fastmcp install claude-desktop main.py
```

Run the consent page locally:

```bash
cd consent
cp .env.example .env   # fill in the public Supabase values
npm install
npm run dev
```

Run the tests:

```bash
uv run pytest
```

## 6. Container deployment

```bash
podman build -t expense-tracker-mcp-server .
podman run --rm --env-file .env -p 8000:8000 expense-tracker-mcp-server
podman compose up --build
```

Route HTTPS traffic to `MCP_PORT`, expose `/mcp`, and set `FASTMCP_SERVER_BASE_URL` to the public origin. Run a single process: pending mutation confirmations are stored in memory.

## 7. MCP tools

- Categories: `list_categories`, `preview_create_category`, `confirm_create_category`
- Expenses: `list_expenses`, `preview_add_expense`, `confirm_add_expense`, `preview_update_expense`, `confirm_update_expense`, `preview_delete_expense`, `confirm_delete_expense`
- Confirmation: `reject_mutation`
- Reports: `summarize_expenses_by_category`, `summarize_expenses_by_day`, `expense_totals`

The server exposes tools only, not MCP resources.

## 8. Mutation confirmation workflow

Every category or expense mutation requires two tool calls:

1. Call the corresponding `preview_*` tool. It validates and resolves the operation but does not modify data.
2. Show the returned message, details and `confirmation_id` to the user.
3. After explicit approval, call the matching `confirm_*` tool with only that ID.
4. If the user declines, call `reject_mutation` with the ID.

A confirmation is valid for `CONFIRMATION_TTL_SECONDS`, belongs to the authenticated user, and applies to the exact previewed values. An identical preview issued before expiry reuses its confirmation ID, including after completion, so refreshes and retries are idempotent. A different preview replaces the user's previous pending preview.

Storage:

- Pending confirmations live in `ConfirmationService` process memory and are not written to Supabase. Restarting the server invalidates them, and instances do not share them.
- Completed expense confirmation IDs are stored in `expenses` under a `(user_id, confirmation_id)` unique constraint, so retries return the same expense instead of inserting a duplicate.
- This suits a single-process deployment. For multiple instances, move pending state to shared storage such as Redis or a database table.

## 9. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Claude never prompts for sign-in, or `/oauth2/authorize` redirects to `horizon.prefect.io` / WorkOS | FastMCP Gateway Authentication is enabled. Disable it (Step 4.3) |
| Claude shows "Resources could not be listed right now" | Harmless or pre-authentication. The server exposes tools only. Authenticate, then run a tool |
| Consent page says `Missing authorization_id` | Expected when opened directly. Start the flow from Claude |
| Consent page says Supabase configuration is missing | Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in Vercel and redeploy |
| Cannot sign in on the consent page | The user must exist and be confirmed (Step 2.1). The page has no sign-up |
| Redirect from Supabase does not reach the consent page | Check the OAuth Server Site URL and Authorization Path (Step 2.3) |
| Token rejected by the server | Signing algorithm mismatch. Use ES256, or set `algorithm="RS256"` for RSA keys |
| `permission denied for table` (SQLSTATE 42501) | Re-check the grants in [supabase/queries.sql](supabase/queries.sql) |
| Tools return no data | `expenses.user_id` must equal the signed-in user's UID |
