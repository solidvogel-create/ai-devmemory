# AI DevMemory: M0-Abschlussbericht

**Datum:** 2026-12-08 · **Branch:** `feature/m0-foundation` (nur lokal) ·
**Basis:** `main` @ `b2e3fc0` · **Bearbeitung:** Claude Code (Claude Opus 5.5) im Auftrag
des Maintainers · **Zweck:** unabhängige Prüfung (z. B. durch ChatGPT)

Alle Aussagen sind am Repository überprüfbar. Jede Behauptung nennt eine Datei, einen Test
oder einen Befehl. Was nicht ausgeführt wurde, steht ausdrücklich unter „Nicht ausgeführt“.

## 1. Tatsächlich erledigte Arbeiten

1. **Repository analysiert.** Vor M0 bestand es aus 6 Commits und enthielt nur Dokumente:
   README, ROADMAP mit M0–M4, CONTRIBUTING, SECURITY, ein Architektur-Absatz, MIT-LICENSE
   und `.gitignore`. Es gab keinen Code. Abweichung von der Masteranweisung: Die Roadmap
   hatte M0–M4 statt M0–M6. Das ist behoben.
2. **Arbeitsumgebung.** Die vorhandene Kopie unter `C:\Users\<user>\OpenSource\ai-devmemory`
   wurde genutzt, kein zweiter Klon. Branch `feature/m0-foundation` von `main` angelegt.
   `.venv` mit pytest, pytest-cov, Ruff und mypy eingerichtet (nur Entwicklungswerkzeuge).
3. **Konkurrenzanalyse.** 18 Werkzeuge untersucht, gestützt auf Primärquellen. Die
   wichtigsten Wettbewerber (SAME, handoff-mcp) wurden mit einer zweiten Suche
   nachgeprüft. Der claude-mem-Ausfall ist als Anwendungsfall ausgewertet.
4. **Architektur.** 14 ADRs im Nygard-Format, Komponentenmodell, Datenmodell und
   Integrationsplan.
5. **Datenmodell als ausführbares SQL** (`src/ai_devmemory/schema/v1_draft.sql`), geprüft
   mit 44 Tests gegen echtes SQLite.
6. **Sicherheits- und Bedrohungsmodell.** STRIDE-Analyse mit 13 Bedrohungen und 10
   normativen Sicherheitsanforderungen.
7. **Projektstruktur.** `src`-Layout, `pyproject.toml`, CLI-Gerüst (`--version`, `env`),
   CI-Workflow und `.gitattributes`.
8. **Teststrategie und Abnahmekriterien** für M0–M6.
9. **Kritische Selbstprüfung** (Abschnitt 9) mit drei Korrekturen.
10. **Fünf lokale Commits.** Kein Push, kein Merge, keine Veröffentlichung.

## 2. Konkurrenzanalyse (Kurzfassung)

Vollständig in `docs/COMPETITIVE_ANALYSIS.md`, mit Quellen und Prüfgrad (P/S/X/n/v).

**Kernerkenntnis:** Die entscheidende Grenze verläuft bei der Frage, ob das Speichern ein
LLM braucht.
- claude-mem, mem0, Graphiti, Letta, Supermemory und Codex Memories hören auf zu
  speichern, sobald Login, Schlüssel oder Anbieter ausfallen.
- Basic Memory, Memory Banks, der MCP-Memory-Server, handoff-mcp, SAME und passoff
  speichern ohne LLM.

LLM-frei zu speichern ist daher **notwendig, aber kein Alleinstellungsmerkmal**.

**claude-mem-Ausfall als Anwendungsfall:**
- Der Observer verlor den Claude-Code-Login und speicherte rund 24 Stunden lang nichts.
- Ein Issue (#1826) hatte stilles Versagen vorhergesagt und wurde geschlossen.
- Abgeleitete Anforderungen: lokale Speicherung, keine Anmeldung für Lesen und Schreiben,
  offline nutzbar, synchrone Commits und Fehlerzustände, die sichtbar gemeldet werden.
  Siehe ADR-0007.

**Wo Wettbewerber bereits weiter sind:**
- SAME: Veraltungserkennung über Datei-Hashes (Lizenz BSL 1.1, Code nicht nutzbar).
- handoff-mcp: deterministischer Kurzbericht mit Token-Budget (MIT; dieser Punkt ist nur
  durch Primärquelle belegt).
- Basic Memory: Markdown- und Obsidian-Integration (AGPL).

**Lizenzlage:**
- MIT und Apache-2.0 sind mit Namensnennung wiederverwendbar.
- AGPL (Basic Memory), GPL (Serena) und BSL (SAME) sind ausgeschlossen.
- claude-mem steht erst ab v13 unter Apache-2.0, davor unter AGPL.
- M0 verwendet **keinen fremden Code** (ADR-0011).

## 3. Alleinstellungsmerkmale (Hypothesen, an Abnahmekriterien gebunden)

| # | Merkmal | Nachweis |
|---|---|---|
| U1 | Typisierte Engineering-Einträge mit Lebenszyklus (Bug und Regel als eigene Typen) | AC-M1-02, AC-M2-03 |
| U2 | Transparente Kontextauswahl: Manifest mit Score und Begründung je Eintrag, byte-identisch reproduzierbar | AC-M2-05/06 |
| U3 | Fehler werden laut gemeldet: keine Warteschlange, `doctor`, Health-Header | AC-M1-07, AC-M2-07 |
| U4 | Prüfbare Portabilität: SHA-256-Manifest, Validierung vor dem Wiederherstellen, Exporte ohne das Tool lesbar | AC-M5-01…05 |
| U5 | Ein Datenbestand, viele Ausgabeformate (AGENTS/CLAUDE/GEMINI.md, MCP, Klartext-Prompt für Ollama) | AC-M3-04 |
| U6 | Keine Laufzeitabhängigkeiten, MIT-Lizenz | Test vorhanden |
| U7 | MCP standardmäßig nur lesend, Schreibrechte je Eintragstyp | AC-M3-02 |

Einordnung: Einzeln betrachtet existieren mehrere dieser Merkmale schon anderswo. Der
Mehrwert liegt in ihrer **Kombination** und muss je Meilenstein durch Tests belegt werden.

## 4. Architekturentscheidungen (`docs/DECISIONS.md`)

**Angenommen (10):**
- 0001 Python ≥ 3.11
- 0002 keine Laufzeitabhängigkeiten
- 0003 SQLite mit FTS5, LIKE als Fallback, explizite `seq`-Rowid
- 0004 eine Datenbankdatei je Projekt
- 0005 typisierte Einträge mit Append-only-Historie
- 0008 gespeicherte Inhalte gelten als nicht vertrauenswürdig
- 0011 Clean-Room-Regel gegenüber Wettbewerbern
- 0012 Dokumentation zuerst auf Englisch, Deutsch ab M6
- 0013 ADRs gesammelt in DECISIONS.md
- 0014 Toolchain

**Vorgeschlagen (4):**
- 0006 deterministische Context Engine
- 0007 Fehler laut melden
- 0009 MCP optional und standardmäßig nur lesend
- 0010 prüfbare Backups

## 5. Erstellte und geänderte Dateien

**Neu:**
- `pyproject.toml`, `.gitattributes`, `.github/workflows/ci.yml`
- `src/ai_devmemory/`: `__init__.py`, `__main__.py`, `cli.py`, `environment.py`,
  `py.typed`, `schema/__init__.py`, `schema/v1_draft.sql`
- `tests/`: `__init__.py`, `conftest.py`, `README.md`, `test_package.py`,
  `test_schema_draft.py`, `test_repository_hygiene.py`
- `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`
- `docs/`: `COMPETITIVE_ANALYSIS.md`, `DECISIONS.md`, `THREAT_MODEL.md`,
  `ACCEPTANCE_CRITERIA.md`, `TEST_STRATEGY.md`, `TEST_REPORT.md`, `PROJECT_STATUS.md`,
  `OPEN_ISSUES.md`, `reports/M0_REPORT.de.md`

**Geändert:** `README.md`, `ROADMAP.md` (M0–M6), `SECURITY.md`, `CONTRIBUTING.md`,
`docs/ARCHITECTURE.md`.

## 6. Ausgeführte Tests und Ergebnisse

Umgebung: Windows 11, CPython 3.13.17, SQLite 3.50.4. Details stehen in
`docs/TEST_REPORT.md`.

| Prüfung | Ergebnis |
|---|---|
| `ruff check .` | bestanden |
| `ruff format --check .` | bestanden |
| `mypy` (strict) | 0 Fehler in 10 Dateien |
| `pytest` | **79 bestanden**, 0 fehlgeschlagen, 0 übersprungen |
| Coverage `src/` | 94 % |
| Wheel-Installation in einer frischen venv | erfolgreich, keine weiteren Pakete, `env`-Exitcode 0, Schema im Wheel enthalten |

**Nicht ausgeführt:**
- GitHub-Actions-Matrix: braucht einen Push.
- Python 3.11 und 3.12.
- Linux und macOS.
- YAML-Validierung der CI-Datei.

## 7. Risiken

- **Markt:** Das Feld ist voll mit kleinen SQLite/MCP-Gedächtnissen. Native Speicher in
  Claude Code und Codex schwächen das Argument „Agenten vergessen“.
- **Speichern ohne LLM** hängt davon ab, dass Agenten die Werkzeuge aktiv aufrufen. Hooks
  dafür sind in M3 geplant (OI-15).
- **Prompt-Injection** über gespeicherte Inhalte lässt sich nur verringern, nicht
  vollständig verhindern.
- **SHA-256** erkennt Beschädigung, aber keine gezielte Manipulation (OI-06).
- **Plattformen:** Nur Windows und Python 3.13 sind tatsächlich getestet.
- **Rechercheaktualität:** Ein Teil der Angaben beruht nur auf Sekundärquellen, zum
  Beispiel „Cursor → Grok Build“.

## 8. Offene Punkte (Auszug aus `docs/OPEN_ISSUES.md`)

**Entscheidungen des Maintainers:**
- **OI-10 (erledigt):** Die lokalen M0-Commits wurden auf die GitHub-noreply-Adresse
  umgeschrieben. Die 6 Commits, die schon auf `origin/main` liegen, behalten die alte
  Adresse; sie zu ändern, würde einen Force-Push auf `main` erfordern.
- **OI-11:** Push und Pull Request für den ersten CI-Lauf.
- **OI-12:** Private Vulnerability Reporting aktivieren.

**Technisch für M1:**
- OI-02 CLI-Kurzname
- OI-08 Actions per SHA pinnen
- OI-16 parallele Schreiber
- OI-17 Anker-Pfad-Constraint zu streng
- OI-18 Standardstatus je Typ

**Umgebung:** claude-mem konnte nicht speichern, und sage/GateGuard verlangten
Bestätigungen. Einen doppelten Klon im temporären Sitzungsordner hat sage am Löschen
gehindert; er bleibt dort liegen. Auf das Repository hat das alles keinen Einfluss.

## 9. Kritische Selbstprüfung (Korrekturen während M0)

1. **FTS-Rowid:** Mit einer TEXT-Primärschlüssel-Tabelle hätte `VACUUM` den FTS-Index
   desynchronisieren können. Behoben durch `seq INTEGER PRIMARY KEY` und einen
   Regressionstest (`test_fts_survives_vacuum`).
2. **Secret-Scan:** Ein Scan ohne Negativtest hätte falsche Sicherheit vorgetäuscht. Dafür
   gibt es jetzt Erkennungstests mit synthetischen Mustern. Der Scan hat während M0
   tatsächlich einen Treffer in einer Testdatei gefunden, der behoben wurde.
3. **ADR-Zählung:** Der Status nannte zunächst 9 angenommene und 5 vorgeschlagene ADRs;
   richtig sind 10 und 4. Korrigiert.

## 10. Git-Status

```
Branch feature/m0-foundation (lokal, kein Upstream), Arbeitsbaum sauber.
origin hat nur main @ b2e3fc0, also wurde nichts gepusht.
Lokale Commits über origin/main hinaus: 7 (fünf Arbeitscommits, dieser Bericht und die
Umstellung auf die noreply-Adresse). Alle mit Autor und Committer
<ID>+solidvogel-create@users.noreply.github.com.
```

Prüfbefehl: `git log --oneline origin/main..feature/m0-foundation`

## 11. Konkreter Arbeitsauftrag für M1 (Functional Core)

**Voraussetzung:** Freigabe von M0 durch den Maintainer und Entscheidung zu OI-10 und
OI-11. Arbeiten auf `feature/m1-core`, abgezweigt von `feature/m0-foundation` (oder nach
dem Merge von `main`).

1. **Schema einfrieren:** `v1_draft.sql` wird `v1.sql`. Dabei OI-17 lösen
   (segmentbasierte Pfadprüfung) und eine Migrationstabelle mit Versionsprüfung einführen.
2. **`paths`:** Datenverzeichnis auflösen (`AI_DEVMEMORY_HOME`, Windows, macOS, XDG),
   Slugs validieren und einen zentralen Pfadvalidator bauen (`..`, absolut, Laufwerk,
   UNC, reservierte Windows-Namen, Symlinks).
3. **`models` und `repository`:** Frozen Dataclasses, Transaktionen, WAL mit
   busy_timeout (OI-16), nur parametrisiertes SQL, FTS5-Suche mit LIKE-Fallback (beide
   Pfade getestet).
4. **`service`:** Validierung von Typ und Status samt Standardstatus je Typ (OI-18),
   Größenlimits, Revision und Ereignis bei jeder Änderung, injizierbare Uhr und UUIDs
   für deterministische Tests.
5. **CLI:** `init`, `projects`, `add`, `show`, `list`, `update`, `delete` (soft),
   `search`, `export --format json|markdown`, `doctor`. Exitcodes dokumentiert.
6. **Export:** JSON mit `format_version` und Markdown, deterministisch, mit Golden-Files
   und Rundlauftest.
7. **Tests:** Fixture, die Sockets blockiert, als Nachweis fehlender Netzwerkzugriffe;
   feindliche Eingaben (AC-M1-05); Coverage ≥ 85 %.
8. **Dokumentation:** ARCHITECTURE, PROJECT_STATUS, TEST_REPORT, CHANGELOG und
   OPEN_ISSUES aktualisieren; neue ADRs für eventuelle Abweichungen.
9. **Abnahme:** AC-M1-01 bis AC-M1-08 lokal; AC-M1-09 (CI-Matrix) erst nach
   Push-Freigabe.

Nicht Teil von M1: Sessions, Context Engine, MCP, Obsidian, Backups.
