# Felles post-it-tavle for Hermes

Alle agenter bruker én metadatafil på GitHub:

**[Åpne tavlen](https://github.com/tussienorway/hermes-swarm-core/blob/coordination/live/coordination/board.json)**

Tavlen ligger på en separat `coordination/live`-branch. Kodeendringer kommer fortsatt som PR-er fra egne featurebrancher. Tavlen gjelder på tvers av repoer, PC-er og agentleverandører; `repo` i hver reservasjon angir hvor arbeidet skjer. Agentnavn alene er ikke en unik arbeider: bruk en stabil økt-ID.

En ChatGPT-arbeider som kun har GitHub-connector og ingen lokal checkout kan lese tavlen med `fetch_file` på ref `coordination/live`. Den skal beholde sitt observerte scope og levere en PR/status til koordinatoren, uten å påstå at CLI-adopsjon har skjedd. Koordinatoren reserverer/frigir scope etter en bekreftet overlevering. Direkte connector-oppdateringer av tavlen må bruke samme fil-SHA og bevare hele gjeldende board; aldri overskriv et gammelt snapshot. Ved manglende CAS-støtte: send overleveringen til koordinatoren og la tavlen stå.

## Ansvarsdeling 20. oktober 2026

| Arbeid | Eier / observasjon | Grense |
|---|---|---|
| TASK-002, SQLite-minne | Andre Codex/ChatGPT-økt, branch `codex/sqlite-memory-20261020`, PR #1 | `core/`, `tests/test_memory.py`, `.github/workflows/memory-tests.yml`, `.gitignore`, `swarm_state/tasks.json` |
| Ødegården | Samme andre økt | Eget repo `tussienorway/odegarden`; denne koordinasjonsendringen redigerer det ikke |
| Content Octopus | Observerte ucommittede endringer i eksisterende lokal `main`-checkout; faktisk arbeider ennå ukjent | `modules/content/`, `tests/test_content.py`; bevar eksisterende diff |
| Lokal Hermes-runtime/minne | Eksisterende lokal Hermes-oppfølging | Egen installasjon/profiler, modellserver og ressursene `tussie/inference`, `tussie/hermes-runtime` |
| Samarbeidsverktøy | Denne Codex-økten, branch `codex/agent-coordination` | `coordination/`, `tests/test_coordination.py`, rotregler og egen CI |
| Motivasjon/affekt | Tidligere offline-arbeid i lokal `majere-core`, branch `codex/appraisal-contract` | Bevar de ucommittede filene. Ukeplanen er fullført; ingen runtime-kobling |

Dette er en datert observasjon, ikke en automatisk heartbeat. Fersk tavle og PR-status avgjør videre arbeid. `observed`-reservasjoner beskytter eksisterende arbeid inntil eieren bekrefter eller overleverer det.

## Slik bruker en ny agent tavlen

Forutsetninger: Python 3.10+ og GitHub CLI (`gh`) med lesing/skriving til det private tavlerepoet. CLI-en bruker eksisterende gh-innlogging. Den trenger ingen modell eller egen API-nøkkel.

Bruk først en ren, separat checkout. `git fetch` og `git worktree add` endrer ikke ucommittede filer i eksisterende checkout:

```powershell
git fetch origin
git worktree add -b codex/egen-oppgave C:/work/hermes-egen-oppgave origin/main
cd C:/work/hermes-egen-oppgave
python -m coordination.board status
```

Inntil kode-PR-en for koordinering er merget, sett `PYTHONPATH` til koordinasjonscheckouten og kjør fra arbeidets faktiske målcheckout; GitHub-tavlen er tilgjengelig allerede. Eksempel på denne PC-en: `$env:PYTHONPATH='C:/Users/auste/Projects/hermes-agent-coordination'`. Ikke hent kode fra `coordination/live`; det er en metadata-branch.

Reserver hele det planlagte scope-et i én operasjon. Bruk en unik branch/checkout per skriver, og eksakte relative fil- eller katalogprefixer. `.` reserverer hele repoet; globs og `..` avvises.

```powershell
python -m coordination.board claim --owner codex-unik-okt --repo tussienorway/hermes-swarm-core --branch codex/egen-oppgave --host pc2 --checkout C:/work/hermes-egen-oppgave --task egen-avklart-leveranse --paths core/gateways tests/test_gateways.py --minutes 60
```

Kommandoen returnerer en claim-ID. **Ikke begynn å skrive før claim er bekreftet.** Før hver redigeringsenhet og commit/push, kontroller de faktiske verdiene fra `git branch --show-current` og `git rev-parse --show-toplevel`, og sjekk samtlige filer som skal endres:

```powershell
python -m coordination.board check --id CLAIM-ID --owner codex-unik-okt --repo tussienorway/hermes-swarm-core --branch codex/egen-oppgave --host pc2 --checkout C:/work/hermes-egen-oppgave --paths core/gateways/router.py tests/test_gateways.py
python -m coordination.board renew --id CLAIM-ID --owner codex-unik-okt --minutes 60
```

`claim` (uten `--observed`), `check`, `renew` og `adopt` kontrollerer også faktisk Git-root/branch og STOP i målcheckouten. Bruk kanonisk Git-root; unngå symlenker, Windows 8.3-aliaser, drive-mapping og hardlink-aliaser, som denne tekstbaserte protokollen ikke kan slå sammen på tvers av maskiner. CLI-en installerer ingen Git-hook. Tavlen er en samarbeidslås, ikke en OS-skrivesperre eller en autorisasjonsmotor. Agenter som ignorerer protokollen kan fortsatt endre filer. Nye agenter må derfor få instruksjonen i oppstarten, og en integrator må gjennomgå PR-er.

Ved overlevering, skriv et kort teknisk notat og frigjør reservasjonen. Ikke frigjør før skriving og eventuell modellprosess har stoppet:

```powershell
python -m coordination.board note --owner codex-unik-okt --text 'PR #N klar; tester: python -m unittest ... bestod. Ingen runtimeendring. Neste: integrator gjennomgar diff.'
python -m coordination.board release --id CLAIM-ID --owner codex-unik-okt
```

Arbeideren kan overta en observasjonsreservasjon fra koordinatoren med `adopt --id CLAIM-ID --owner EKSISTERENDE-EIER-ID --minutes 60` fra den registrerte checkouten etter å ha verifisert scope. Hvis den registrerte checkouten er feil eller arbeidet mangler en separat checkout, stopp og overlever/frigi reservasjonen før en ny reservasjon med riktig metadata opprettes. Observasjon av en ekstern checkout kan ikke sjekke STOP på den andre maskinen. Adopsjon kontrollerer dette lokalt og registrerer arbeiderens egen bekreftelse. Eierskap er metadata, ikke autentisert agentidentitet; alle skrivere bruker GitHub-rettighetene sine.

## Når noe er opptatt eller utilgjengelig

- To agenter som reserverer samtidig bruker samme GitHub-fil-SHA som sammenligningsverdi. Bare én oppdatering vinner. Taperen leser på nytt og kjører alle konfliktkontroller igjen før et avgrenset nytt forsøk.
- En utløpt reservasjon blokkerer fortsatt andre. Den gamle arbeiderens `check` og `renew` feiler. Eieren må stoppe, overlevere/frigi og reservere på nytt. Utløp eller taushet betyr aldri samtykke til overtakelse.
- Ved skrive-timeout leter CLI-en etter den unike operasjonskvitteringen gjennom en fersk lesing. Uten bekreftet kvittering gjentas ingen skriv, og arbeid starter ikke. Les `status`/`receipts` før videre avklaring.
- Ved frakoblet GitHub eller korrupt/manglende tavle gis ingen ny skrivetillatelse. Les/review er fortsatt mulig. En eksisterende fil skal aldri automatisk erstattes av en tom tavle.
- Tavlen beholder operasjonskvitteringer og claims. Notatvisningen er begrenset til de siste 100; Git-historikken bevarer eldre versjoner. Ved 700 KB må historikk arkiveres av en eksplisitt eier, ikke slettes automatisk.
- For global stans: `python -m coordination.board pause --owner DIN-ID --reason 'Vedlikehold'`. `resume` krever en begrunnelse. Under pause er status, notat og release mulig. Lokal `STOP` blokkerer alle mutasjoner i den lokale CLI-en; status er lesbar.

## Én integrator og små PR-er

Den som koordinerer tar ansvar for innfletting, felles oppgavestatus og eventuelle overlappende rotfiler. Andre arbeidere skriver egne tavlenotater. En bestått test alene avgjør ikke hvem som skal overskrive en konkurrerende endring.

Denne Codex-økten koordinerer innføringen av tavlen. AGY beholder sin eksisterende rolle som Git Master. For en konkret innflettingsrunde skal én navngitt integrator være avtalt i tavlen; andre agenter åpner PR-er og lar dem stå til gjennomgang.

Ikke auto-merge, force-push, flytt filer mellom repoer, bytt branch i andres checkout, stash andres diff, avslutt arbeidere eller restart runtime som del av samordningen. Bekreft meldingens levering og faktisk adopsjon hver for seg.

## Oppstart og verifikasjon

Tavlen initialiseres én gang på en separat `coordination/`-branch basert på en kjent commit. `init` lager filen uten eksisterende SHA og feiler hvis den allerede finnes. Den lager eller nullstiller ikke brancher.

```powershell
python -m unittest discover -s tests -p test_coordination.py -v
```

Testene dekker samtidige krav, konflikt ved forelder/barn-prefixer og Windows-case, eierskap til branch/checkout, inference på tvers av repoer, utløp, pause, observasjon/adopsjon, feil SHA, tvetydig timeout og CLI-feilkoder. De bruker syntetiske metadata uten nettverk eller modeller.

Ved publisering 20. oktober bestod 24 lokale tester og et overlappende krav mot den faktiske tavlen ble avvist uten endring av fil-SHA. GitHub Actions kunne ikke starte: `startup_failure`, null jobber, path `BuildFailed`; nærmere årsak er ikke tilgjengelig i API-diagnostikken. Dette gjelder også push/PR-oppstart og er ikke en grønn CI-kjøring. Se `development_log.jsonl` for bevis og oppfølging.

## Inspirasjon og API-grunnlag

- [Anthropic: Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler), 5. februar 2026: små oppgavelåsefiler og separate arbeidskopier. Dette er eksempelet som ligner brukerens beskrivelse av post-it-lapper; det er ikke identifisert som en OpenAI/Hugging Face-hendelse.
- [GitHub: Create or update file contents](https://docs.github.com/en/rest/repos/contents#create-or-update-file-contents): fil-SHA ved oppdatering og konfliktrespons. Vi bruker en felles fil for å gjøre kontroll av flere reserverte ressurser atomisk.
