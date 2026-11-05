# SQLite-minne for svermen

TASK-002: varig, navneromsdelt JSON-lagring uten eksterne avhengigheter.
Python 3.10 eller nyere. Ingen Honcho-konto eller GPU trengs.

```python
from core.memory import SQLiteMemoryStore
with SQLiteMemoryStore("swarm-memory.sqlite3") as memory:
    memory.put("hermes:content", "siste-utkast", {"tittel": "Høst i hagen"})
    print(memory.get("hermes:content", "siste-utkast").value)
```

Foreldremappen må eksistere. Bruk en egen databasefil. Aldri pek adapteren mot
eksisterende Hermes- eller memory-rag-databaser. Ingen eksisterende minner migreres.
Navnerom er organisering, ikke en tilgangskontroll mot kode med filtilgang.
SQLite-filen er ikke kryptert; ikke legg nøkler eller passord i minnet.

Kontrakt: put erstatter samme nøkkel innen samme navnerom, get gir Memory eller None,
list sorterer på nøkkel med limit/offset, delete gir bool. Hvert skriv committes atomisk.
Lås beskytter delte tråder; WAL og busy timeout håndterer flere prosesser.

Eksisterende memory-rag i majere-core er vurdert. Den tilbyr semantisk søk med
modellavhengigheter og et eget skjema. Denne lille adapteren lagrer svermens
arbeidstilstand og innholdshistorikk, og erstatter ikke RAG-systemet.
MemoryStore-protokollen åpner for en senere Honcho-adapter; ingen slik adapter er implementert.

Test fra repo-roten:
```
python -W error -m unittest discover -s tests -p "test_memory.py" -v
```
