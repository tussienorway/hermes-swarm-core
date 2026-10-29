# 🛡️ SWARM PROTOKOL: ZERO-TOUCH MULTI-AGENT AUTONOMY

Dette dokumentet definerer reglene for hvordan **Antigravity (AGY)**, **Codex**, **Hermes** og **Grokbot** opererer i dette repoet uten å kreve unødvendig manuell input fra brukeren (Tussie).

## Samordning før skriving (20. oktober 2026)

Følg [AGENTS.md](AGENTS.md) og [den felles post-it-tavlen](coordination/README.md). Egen branch og checkout per skriver; atomisk reservasjon av oppgave/filer/ressurser før kodearbeid. `tasks.json` er en backlog, ikke en lås. Arbeidere fører egne tavlenotater; én integrator oppdaterer felles status og fletter gjennom PR. Ingen direkte push til `main`, force-push eller automatisk overtakelse av foreldede reservasjoner. Beståtte tester gir ikke rett til å overskrive andres arbeid. Denne seksjonen erstatter den eldre claim/commit-flyten nedenfor der de er i konflikt.

---

## 1. Hovedprinsipp
- **Maksimal autonomi:** Ta beslutninger basert på målene i `tasks.json` og arkitekturprinsippene. Spør aldri brukeren om trivielle valg (f.eks. navngivning av variabler, oppdeling av filer, standardkonfigurasjon).
- **Test-drevet sannhet:** Koden er gyldig hvis testene passerer og den oppfyller spesifikasjonen.

---

## 2. Arbeidsflyt for en oppgave

```mermaid
flowchart TD
    Fetch["1. Les backlog og fersk post-it-tavle"] --> Claim["2. Reserver scope atomisk; egen branch og checkout"]
    Claim --> Work["3. Skriv kode / implementer modulen"]
    Work --> Test["4. Kjør automatisk test / verifisering"]
    Test --> Pass{"Test passed?"}
    Pass -- "Ja" --> Commit["5. Eierskapssjekk, commit, PR og overlevering til integrator"]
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
