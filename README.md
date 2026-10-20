# 🧠 HERMES-SWARM-CORE: Autonomous Multi-Agent OS

Et autonomt, multi-agent rammeverk designet for samarbeid mellom **Antigravity (AGY)**, **Codex**, **Hermes** og **Grokbot** for å bygge, automatisere og drifte agent-arbeidsflyter med minimal brukerinngripen (*Zero-Touch AI Swarm*).

Inspirert av arkitekturen i *Hermes Agent Masterclass*:
- **Persistent Langtidsminne:** Honcho-integrert kontekst og sjel (*Soul*).
- **Kommunikasjonskanaler:** Telegram Topics (faner) & iMessage Gateway.
- **Eksekvering & Verktøy:** Composio, Firecrawl web-scraping, Google Workspace CLI.
- **Innholds- og forretningsmotor:** Content Octopus, automatiske karuseller, lead generation og periodiske cron-jobber.

---

## 🤖 Swarm Roller & Ansvar

| Agent | Rolle | Mandat |
|---|---|---|
| **Antigravity (AGY)** | System Orchestrator & Git Master | Filstruktur, audit-logging, branch-merging, helsesjekk og overordnet flyt |
| **Codex** | Code Architect & Engine Builder | Kjerneimplementasjon, backend API-er, datastrukturer, enhetstesting |
| **Hermes** | Tool Operator & Runtime Specialist | MCP-integrasjoner, Composio, Telegram/iMessage gateways, scraping, cron |
| **Grokbot** | Intelligence, Research & Content Engine | Markedsanalyse, innholdsproduksjon (Content Octopus), sosiale medier, personas |

---

## ⚡ Zero-Touch Operasjonsregler
Agenter opererer etter reglene i [`SWARM_RULES.md`](./SWARM_RULES.md):
1. **Oppgaver administreres i `swarm_state/tasks.json`:** Agenter plukker neste oppgave, oppdaterer status (`in_progress` -> `completed`), og logger endringer.
2. **Automatisk verifisering:** Koden skal testes og verifiseres før oppgaver markeres som ferdige.
3. **Konfliktforebygging:** Bruk [den felles post-it-tavlen](coordination/README.md) før skriving. Egen branch/checkout og atomiske reservasjoner hindrer dobbeltarbeid. En integrator gjennomgår PR-er og avklarer overlapp; beståtte tester gir ingen rett til å overskrive andres arbeid.
