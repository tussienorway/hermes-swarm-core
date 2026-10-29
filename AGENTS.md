# Agentarbeid i Hermes Swarm Core

Les [SWARM_RULES.md](SWARM_RULES.md) og [coordination/README.md](coordination/README.md) før skriving.

- Bruk egen branch og egen checkout/worktree per skriver. Ikke bytt branch eller stash i en annens arbeidskopi.
- Samordning for alle Hermes-repoene ligger i `tussienorway/hermes-swarm-core`, branch `coordination/live`, fil `coordination/board.json`. Les den ferskt; en lokal kopi eller `tasks.json` gir ikke eierskap.
- Reserver repo, oppgave, filer, branch, checkout og eventuelle felles ressurser atomisk med `python -m coordination.board claim ...`. Kjør `check` før hver avgrensede redigering og før commit/push. Se konkrete kommandoer i veiledningen.
- En reservasjon merket `observed` er registrert av koordinatoren. Den blokkerer dobbeltarbeid, men er ikke en bekreftet heartbeat fra arbeideren. Arbeideren må bruke `adopt` eller avgi en overlevering og `release`.
- Ved konflikt, utløpt reservasjon, ukjent skrivestatus, STOP eller utilgjengelig tavle: stans skriving til området. Velg uavhengig arbeid eller les/review uten sideeffekter. Ikke overta automatisk.
- GitHub-tavlens `pause` stanser nye claims, fornyelse, adopsjon og eierskapssjekker. Lokal `STOP` stanser alle lokale mutasjonskommandoer og `check`. Ingen omstart av tjenester under STOP.
- Endringer til `main` går gjennom PR. Ingen direkte push til `main`, force-push, bred reset/clean eller automatisk merge. En integrator avklarer overlapp og oppdaterer felles `tasks.json` etter gjennomgang; arbeiderne bruker egne tavlenotater til status.
- Ikke kjør lokal inferens eller endre gateway/profil uten en fersk reservasjon av både `tussie/inference` og `tussie/hermes-runtime`, i tillegg til eksisterende brukermandat. En reservasjon gir ingen nye systemtillatelser.
- Legg bare tekniske metadata på tavlen: scope, status, testkommando/resultat og PR-lenke. Ingen samtaler, prompts, minner, skjermbilder eller nøkler.

Dette er en samarbeidsprotokoll. Den avbryter ikke andre agenter og endrer ikke runtime automatisk. Ikke påstå at en melding er lest eller at en arbeider følger reglene bare fordi meldingen er levert.
