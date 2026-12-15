# Lab 1: Why WAG

## The problem

Picture a helpdesk team running 30 AI agents against a ticketing MCP server. The usual
setup is **one API key in a secret store**, shared by every agent.

Ask yourself:

1. The audit log says "API key `sk-helpdesk` closed ticket #101". **Which agent did it?**
2. One agent's container is compromised. **How do you cut it off** without breaking the other 29?
3. Agents are created and destroyed every few minutes. **Who rotates and distributes** the key?
4. The read-only triage agent and the fixer agent share the key. **How is triage kept read-only?**

With a shared secret the answers are: you can't tell, you can't (rotate for everyone), someone
with a pager, and you can't. Per-agent API keys fix 1 and 2 but make 3 much worse.

## The WAG answer

WAG works like **single sign-on, but for agents**:

| SSO for people | WAG for agents |
|---|---|
| Your IdP knows who you are | The agent's **platform** (its Workload Identity Provider, WIP) knows which agent it is |
| IdP signs an assertion (SAML/OIDC) | WIP signs a **WAG**: a JWT, `typ: oauth-wag+jwt`, living ~45 seconds |
| Each app trusts the IdP once | Each **authorization server** registers the WIP once |
| No password per app | No secret per agent per server |

## The four parties

| Party | Job | In this repo |
|---|---|---|
| Workload Identity Provider | Run by the platform. Gives every agent a stable identifier and signs its WAGs. | `wag_lab/wip` |
| Agent | The workload. Gets a WAG from its platform and swaps it for an access token. | `wag_lab/agent` |
| Authorization server | Trusts registered WIPs, applies policy, issues access tokens. | `wag_lab/authz` |
| Resource (MCP server) | Accepts ordinary access tokens. Needs no WAG support at all. | `wag_lab/mcp_server` |

Three phases: **register** the WIP once → each agent gets an **identifier** → a **grant
exchange** each time the agent needs access.

## Exercise

Without reading further, predict:

- Where does the agent's identity in the MCP server's audit log come from?
- Why does the AS never need to know about a new agent before it first shows up?
- Why are WAGs so short-lived, and why are there no refresh tokens?

You'll check your answers in labs 4 to 6.

Next: [Lab 2: Anatomy of a WAG](../02-anatomy/README.md)
