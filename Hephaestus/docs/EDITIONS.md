# Products, editions and the super admin

AgentForge is one codebase sold as three products. Each customer deployment gets only the products it bought;
everything else does not exist for them: no menu, no page, no API route (404).

| Product | Module key | What the customer can do |
|---|---|---|
| Agentic AI platform | `agent_studio` | Build agents and workflows: canvas, hephaestus, node types, integrations, company data |
| Agentic OS | `agentic_os` | Run and govern agents: usage and cost, quotas, data retention (registry, policies and fleet view come next) |
| App builder | `app_builder` | Build business apps from pages, entities and lifecycles (reserved; not built yet) |

Always on, whatever the edition: sign-in, workspaces and members, saved keys, files, audit log.
Running agents (runs, chat, approvals, tasks, webhooks, consent) is on when either agent product is on.

## Editions (set at deploy time)

| `AGENTFORGE_EDITION` | Products |
|---|---|
| `full` | all three |
| `agent-platform` | Agentic AI platform |
| `agentic-os` | Agentic OS |
| `platform-and-os` | Agentic AI platform + Agentic OS |
| `app-builder` | App builder |

`AGENTFORGE_MODULES=agent_studio,agentic_os` overrides the edition with an explicit list. A misspelled edition or
module stops the API at startup, so a typo can never ship the wrong product.

## Two layers

1. **Licence (deploy time):** `AGENTFORGE_EDITION` / `AGENTFORGE_MODULES`. Only a redeploy changes it.
2. **Switchboard (run time):** people listed in `AGENTFORGE_SUPERADMIN_EMAILS` see **Settings → Modules** and can
   switch licensed products off and on. They cannot switch on anything outside the licence. Every change is written
   to the audit log. No data is deleted when a product is switched off.

Super admins are named in the deployment config, never granted from the UI, so a workspace owner cannot make
themselves a super admin.

## How it is enforced

- **API:** `module_gate` middleware (`apps/api/app/main.py`) checks every request against `ROUTE_RULES` in
  `apps/api/app/services/editions.py` and answers 404 for routes of a module that is off. This is the real lock.
- **Web:** `apps/web/lib/modules.tsx` reads `/platform/modules` (which lists only enabled products), hides menus and
  buttons, and shows "Page not found" for pages of a product that is off. This keeps the UI tidy; it is not the lock.

To move a route to another product, change `ROUTE_RULES` and `modulesForPath` together.

## Example: a customer who only gets the Agentic OS

```bash
# infra/production.env
AGENTFORGE_EDITION=agentic-os
AGENTFORGE_SUPERADMIN_EMAILS=admin@customer.example
```

They see Agents, Tasks, Settings (team, usage, data keeping, activity log). The canvas, hephaestus, integrations and
company-data setup are gone from the UI and answer 404 in the API. Agents are built by us in a `full` or
`agent-platform` deployment and delivered to them (agent import is on the roadmap).

## Not done yet

- Feature-level permission keys inside a product (`module.feature.action`) on top of the workspace roles.
- Agent import/export packages for OS-only customers.
- A signed licence file for air-gapped deployments instead of an environment variable.
