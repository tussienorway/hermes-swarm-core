# 🛡️ SWARM PROTOKOL: ZERO-TOUCH MULTI-AGENT AUTONOMY

Dette dokumentet definerer reglene for hvordan **Antigravity (AGY)**, **Codex**, **Hermes** og **Grokbot** opererer i dette repoet uten å kreve unødvendig manuell input fra brukeren (Tussie).

---

## 1. Hovedprinsipp
- **Maksimal autonomi:** Ta beslutninger basert på målene i `tasks.json` og arkitekturprinsippene. Spør aldri brukeren om trivielle valg (f.eks. navngivning av variabler, oppdeling av filer, standardkonfigurasjon).
- **Test-drevet sannhet:** Koden er gyldig hvis testene passerer og den oppfyller spesifikasjonen.

---

## 2. Arbeidsflyt for en oppgave

```mermaid
flowchart TD
    Fetch["1. Les swarm_state/tasks.json & finn neste ledige oppgave"] --> Claim["2. Sett task.status = 'in_progress' & task.assigned_to = Agent"]
    Claim --> Work["3. Skriv kode / implementer modulen"]
    Work --> Test["4. Kjør automatisk test / verifisering"]
    Test --> Pass{"Test passed?"}
    Pass -- "Ja" --> Commit["5. Git commit med tydelig melding & sett task.status = 'completed'"]
    Pass -- "Nei" --> Fix["6. Diagnostiser, fiks feil (maks 3 iterasjoner)"]
    Fix --> Test
```

---

## 3. Rolleavgrensning

### Antigravity (AGY)
- Administrerer repo-struktur, synkronisering, audits og tilstand (`swarm_state/`).
- Sørger for at ingen agenter overskrider ressursgrenser eller skaper git-konflikter.

### Codex
- Bygger fundamentet i `core/` og `modules/`.
- Skriver type-definisjoner, datamodeller og enhetstester (`tests/`).

### Hermes
- Bygger runtime-adaptere for verktøy (MCP, Composio, Firecrawl, Telegram, iMessage).
- Setter opp automatiserte cron loops og deterministiske hooks.

### Grokbot
- Bygger og drifter `modules/content/` (Content Octopus, SoMe-automatisering, prompt personas).
- Produserer analyse av markedstrender og innholdsformater.

---

## 4. Tilstandsfiler
- `swarm_state/tasks.json`: Aktiv oppgavekø og historikk.
- `swarm_state/heartbeat.json`: Siste kjørte agent, tidsstempel og status.
- `.ai_state_log.md`: Kontinuerlig audit-logg over utførte operasjoner.
