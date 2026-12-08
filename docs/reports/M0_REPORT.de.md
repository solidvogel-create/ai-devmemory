# AI DevMemory: M0-Abschlussbericht

**Datum:** 2026-12-08 · **Branch:** [`feature/m0-foundation`](https://github.com/solidvogel-create/ai-devmemory/tree/feature/m0-foundation) ·
**Pull Request:** [#1](https://github.com/solidvogel-create/ai-devmemory/pull/1) (offen, nicht gemergt) ·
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
10. **Commits und Veröffentlichung.** Zunächst nur lokal committet. Nach Freigabe auf die
    GitHub-noreply-Adresse umgestellt, gepusht, CI geprüft (9/9 grün) und Pull Request #1
    gegen `main` erstellt. Kein Merge, kein Force-Push, kein Release.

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

**GitHub Actions** ([Lauf 48075118848](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48075118848), Commit `31ea5ec`):
beim ersten Versuch **9/9 Jobs grün**, keine Korrekturen nötig. Jeder Job führte Installation,
`env`, Ruff, Ruff-Format, Mypy und Pytest aus.

| Betriebssystem | Python 3.11 | Python 3.12 | Python 3.13 |
|---|---|---|---|
| ubuntu-latest | 79 bestanden (SQLite 3.46.1) | 79 bestanden (3.46.1) | 79 bestanden (3.46.1) |
| windows-latest | 79 bestanden (SQLite 3.45.1) | 79 bestanden (3.49.1) | 79 bestanden (3.50.4) |
| macos-latest | 79 bestanden (SQLite 3.45.1) | 79 bestanden (3.49.1) | 79 bestanden (3.50.4) |

FTS5 war auf allen Runnern verfügbar. Nach der CI wurden die lokalen Prüfungen wiederholt,
alle grün.

**CI auf dem PR-Stand `2750bf0`:** Push-Lauf [48076853351](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076853351) und
Pull-Request-Lauf [48076861762](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076861762), zusammen **18/18 Jobs grün**, jeweils
79 Tests bestanden.

Drei macOS-Jobs wurden vorher abgebrochen, ohne dass ein einziger Schritt lief. GitHub
meldete „job was not acquired by Runner“ und Kapazitätsengpässe bei macOS-Runnern; es
waren also keine Testfehler. Nur diese Jobs wurden neu gestartet (`gh run rerun --failed`)
und liefen dann grün. Code wurde dafür nicht geändert. Details in `docs/TEST_REPORT.md`
(Lauf M0-4).

**Nicht ausgeführt:**
- LIKE-Fallback ohne FTS5: Er wird erst in M1 implementiert, und kein Runner hat ein
  SQLite ohne FTS5.
- Formale YAML-Validierung der CI-Datei. Indirekt belegt, weil GitHub den Workflow
  angenommen und ausgeführt hat.

## 7. Risiken

- **Markt:** Das Feld ist voll mit kleinen SQLite/MCP-Gedächtnissen. Native Speicher in
  Claude Code und Codex schwächen das Argument „Agenten vergessen“.
- **Speichern ohne LLM** hängt davon ab, dass Agenten die Werkzeuge aktiv aufrufen. Hooks
  dafür sind in M3 geplant (OI-15).
- **Prompt-Injection** über gespeicherte Inhalte lässt sich nur verringern, nicht
  vollständig verhindern.
- **SHA-256** erkennt Beschädigung, aber keine gezielte Manipulation (OI-06).
- **Plattformen:** Alle drei Betriebssysteme mit Python 3.11–3.13 sind in der CI
  getestet. Lokal getestet ist nur Windows mit Python 3.13.
- **Rechercheaktualität:** Ein Teil der Angaben beruht nur auf Sekundärquellen, zum
  Beispiel „Cursor → Grok Build“.

## 8. Offene Punkte (Auszug aus `docs/OPEN_ISSUES.md`)

**Entscheidungen des Maintainers:**
- **OI-10 (erledigt):** Die lokalen M0-Commits wurden auf die GitHub-noreply-Adresse
  umgeschrieben. Die 6 Commits, die schon auf `origin/main` liegen, behalten die alte
  Adresse; sie zu ändern, würde einen Force-Push auf `main` erfordern.
- **OI-11 (erledigt):** Gepusht, CI grün, [PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1) offen. Gemergt wird erst
  nach der unabhängigen Abnahme.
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

## 10. Git-Status und GitHub-Links

- **Repository:** https://github.com/solidvogel-create/ai-devmemory
- **Branch:** [`feature/m0-foundation`](https://github.com/solidvogel-create/ai-devmemory/tree/feature/m0-foundation), basiert auf
  `main` @ [`b2e3fc0`](https://github.com/solidvogel-create/ai-devmemory/commit/b2e3fc0). `main` ist unverändert.
- **Pull Request:** [#1 „M0: analysis, architecture and project foundation“](https://github.com/solidvogel-create/ai-devmemory/pull/1),
  Status offen, mergeable, Merge-Status `CLEAN`, 18/18 Checks erfolgreich, nicht gemergt.
- **CI:** [Lauf 48075118848](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48075118848) auf `31ea5ec`, 9/9 grün;
  auf `2750bf0` [Lauf 48076853351](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076853351) und [Lauf 48076861762](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076861762), 18/18 grün.
- **Autor und Committer** aller M0-Commits: GitHub-noreply-Adresse.

| Commit | Nachricht |
|---|---|
| [`73b3a96`](https://github.com/solidvogel-create/ai-devmemory/commit/73b3a96) | Add package skeleton, draft schema v1 and validation tests |
| [`915e93d`](https://github.com/solidvogel-create/ai-devmemory/commit/915e93d) | Document competitive analysis, ADRs, architecture and threat model |
| [`e75cb4d`](https://github.com/solidvogel-create/ai-devmemory/commit/e75cb4d) | Align roadmap with milestones M0-M6 and define acceptance criteria |
| [`7ab1453`](https://github.com/solidvogel-create/ai-devmemory/commit/7ab1453) | Add agent guides, CI workflow and expand project documents |
| [`1e7e24d`](https://github.com/solidvogel-create/ai-devmemory/commit/1e7e24d) | Add repository hygiene tests and M0 status, test report and open issues |
| [`a555849`](https://github.com/solidvogel-create/ai-devmemory/commit/a555849) | Add M0 completion report (German) for independent review |
| [`31ea5ec`](https://github.com/solidvogel-create/ai-devmemory/commit/31ea5ec) | Record switch to GitHub noreply commit address (OI-10) |
| [`2750bf0`](https://github.com/solidvogel-create/ai-devmemory/commit/2750bf0) | Record first CI results, PR link and commit SHAs in M0 documents |

Ein abschließender Dokumentations-Commit trägt den finalen CI-Status und die
korrigierten Kriterien AC-M0-11 und AC-M0-13 ein. Seine SHA und seine CI stehen im PR
und in der Übergabe; ein Dokument kann seine eigene SHA nicht enthalten.

Prüfbefehle:
`git log --oneline origin/main..origin/feature/m0-foundation` ·
`gh run view 48075118848` · `gh pr view 1`

## 11. Konkreter Arbeitsauftrag für M1 (Functional Core)

**Voraussetzung:** Abnahme von M0 und Merge von PR #1 durch den Maintainer. Arbeiten auf `feature/m1-core`, abgezweigt von `feature/m0-foundation` (oder nach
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
