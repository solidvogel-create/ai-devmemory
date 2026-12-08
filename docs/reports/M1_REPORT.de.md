# AI DevMemory: M1-Abschlussbericht

**Datum:** 2026-12-08 · **Meilenstein:** M1 (Functional Core) · **Branch:**
`feature/m1-core` (Basis: `main` @ `a91d5bf`) · **Version:** 0.1.0.dev0 ·
**Status:** abgenommen und nach Freigabe **gemergt** (PR #2, Merge-Commit `1b2825c` auf
`main`). Git- und CI-Daten stehen in Abschnitt 10.

Dieser Bericht dient der unabhängigen Abnahme. Er nennt nur Prüfungen, die tatsächlich
ausgeführt wurden; die Belege stehen in `docs/TEST_REPORT.md`.

## 1. Ergebnis in Kürze

M1 liefert ein lauffähiges Kommandozeilenprogramm. Es legt Projekte an, speichert und
ändert typisierte Einträge, durchsucht sie, exportiert und importiert sie und prüft den
Zustand der Datenbank. Die Abnahmekriterien AC-M1-01 bis AC-M1-08 sind lokal erfüllt;
AC-M1-09 (CI) ist in Abschnitt 10 belegt.

| Prüfung | Ergebnis (lokal, Windows 11, Python 3.13.17, SQLite 3.50.4) |
|---|---|
| `ruff check .` | bestanden |
| `ruff format --check .` | bestanden |
| `mypy` (strict, `src` + `tests`) | keine Fehler in 30 Dateien |
| `pytest --cov --cov-fail-under=85` | 612 bestanden, 2 übersprungen, 0 fehlgeschlagen (Stand nach der Codeprüfung, Abschnitt 2a) |
| Coverage von `src/` (Zeilen + Zweige) | 98,41 % (Schwelle 85 %) |
| Wheel in frischer Umgebung | installiert ohne weitere Pakete; `init`, `add`, `search`, `doctor`, `export` laufen |

Der übersprungene Test prüft einen Symlink, der aus dem Datenverzeichnis herausführt. Das
lokale Windows-Konto darf keine Symlinks anlegen; in der CI lief der Test auf allen drei
Betriebssystemen (dort ohne übersprungene Tests).

## 2. Zusatzanforderungen aus der unabhängigen ChatGPT-M0-Abnahme

Die neun Anforderungen gingen nach dem ersten M1-Push ein. Jede wurde gegen den Stand
geprüft; umgesetzt wurde nur, was tatsächlich fehlte. Fünf waren bereits erfüllt, vier
brauchten Ergänzungen. Die Testnamen stehen in `docs/ACCEPTANCE_CRITERIA.md` (RQ-01 bis
RQ-09), die Messwerte in `docs/TEST_REPORT.md`, Lauf M1-3.

| Nr. | Anforderung | Ergebnis der Prüfung | Nachweis | Offene Einschränkung |
|---|---|---|---|---|
| 1 | Append-only-Historie gegen `INSERT OR REPLACE` absichern | **Lücke bestätigt und geschlossen.** Vorher überschrieb `INSERT OR REPLACE` Revisionen und Audit-Einträge ohne Fehler | neue Trigger `entry_revision_no_replace`, `event_log_no_replace`; 5 neue Tests in `test_schema.py` | Trigger schützen vor fehlerhaftem SQL, nicht vor jemandem mit Schreibzugriff auf die Datei |
| 2 | Ein Projekt pro Datenbank erzwingen | **Lücke bestätigt und geschlossen.** Vorher wurde ein zweites Projekt angenommen | neuer Trigger `project_single`; 6 neue Tests | Löschen der Projektzeile wird nicht verhindert, aber als Speicherfehler gemeldet |
| 3 | Atomare Transaktionen für Eintrag, Revision, Audit-Ereignis | bereits erfüllt | Rollback-Test für Anlegen, Ändern, Löschen; 4 weitere Tests | keine |
| 4 | Parallele Schreibzugriffe mit Regressionstests | bereits erfüllt | 4 Prozesse gleichzeitig: 80 neue Einträge, 20 Änderungen an einem Eintrag, nichts verloren | feste Wartezeit 5 s (OI-24) |
| 5 | FTS5 und LIKE-Ersatz vollständig testen | bereits erfüllt; **ergänzt** um einen Test mit simuliertem SQLite ohne FTS5 | 85 Suchtests auf beiden Wegen; 1 neuer Test | kein CI-Rechner hat ein echtes SQLite ohne FTS5 |
| 6 | Secret-Scanner verbessern, Git-Historie gesondert prüfen | **ergänzt:** 13 statt 6 Muster im Repository-Scan, 10 statt 4 in der Warnung beim Speichern, neuer Scan der gesamten Historie | Historie (22 Commits) ohne Fund; 9 neue Tests | erkennt nur bekannte Formate; 7 alte Commits tragen eine private Autor-Adresse (siehe unten) |
| 7 | Actions auf vollständige, verifizierte Commit-SHAs pinnen | bereits erfüllt | 40-stellige SHAs; GitHub meldet beide Commits als signaturgeprüft | Runner-Images und Entwicklungswerkzeuge sind nicht gepinnt |
| 8 | Doppelte CI-Ausführungen vermeiden | **geändert:** ein Lauf je Änderung | `push` nur noch für `main`, Branches über `pull_request` | Branches ohne Pull Request werden nicht von der CI geprüft |
| 9 | Destruktive Operationen nur mit expliziter Freigabe | bereits erfüllt | `delete` ist umkehrbar; `--force` ist ausdrücklich und sichert vorher; `import` überschreibt nie; kein Force-Push, kein Merge ohne Freigabe | das Programm kann nichts endgültig löschen |

**Befund aus der Historienprüfung, Entscheidung nötig:** Der Merge-Commit von PR #1
(`a91d5bf`) trägt Ihre private E-Mail-Adresse als Autor, weil GitHub beim Merge über die
Weboberfläche die Hauptadresse des Kontos einsetzt. Zusammen mit den sechs ersten Commits
sind es sieben. Ändern ließe sich das nur durch Umschreiben von `main` (Force-Push, nicht
vorgesehen). Damit der Merge von PR #2 nicht einen achten erzeugt, sollte vorher in den
GitHub-E-Mail-Einstellungen „Keep my email addresses private" aktiviert werden (OI-10).
Ein neuer Test schlägt sonst auf `main` fehl.

**Erledigt:** Die Einstellung wurde laut Maintainer aktiviert. PR #2 wurde zusätzlich
lokal mit der noreply-Identität gemergt; der Merge-Commit `1b2825c` trägt keine private
Adresse, es blieb bei sieben.

## 2a. Befunde der ergänzenden statischen Codeprüfung (M1-R01 bis M1-R04)

Alle vier Befunde ließen sich mit Tests reproduzieren und sind behoben. Die Tests
wurden zuerst allein gepusht (`9c42dc9`); der CI-Lauf 48139275404 zeigt den Zustand
vor der Korrektur: 8 fehlgeschlagen, 605 bestanden auf Linux und macOS.

| Befund | Bestätigt | Vorher | Korrektur | Verbleibende Grenze |
|---|---|---|---|---|
| M1-R01 Verknüpfungen auf `memory.db` | ja | Symlink, Hardlink und Kopie von Projekt `alpha` ließen sich als Projekt `beta` öffnen | Symlink wird abgelehnt; eine Datenbank, deren gespeicherter Projektname nicht zum Verzeichnis passt, wird abgelehnt | Prüfung beim Öffnen; wer im Datenverzeichnis schreiben darf, kann Dateien danach austauschen. Von Hand umbenannte Projektverzeichnisse öffnen nicht mehr |
| M1-R02 `init --force` bei aktivem Zugriff | ja | Linux/macOS: ein währenddessen bestätigter Schreibvorgang fehlte in der Sicherung. Windows: kein Verlust, aber rohe Fehlermeldung | Das Write-Ahead-Log wandert immer mit der alten Datenbank und wird nie gelöscht; nicht verschiebbare Datenbank ist ein Konflikt (Exit-Code 5), nichts verändert | Ein Prozess, der die alte Datenbank noch offen hat, schreibt nicht in die neue; seine späteren Schreibvorgänge landen in der Sicherung oder schlagen fehl |
| M1-R03 Ersatzweg ohne Hardlinks | ja, nur Linux/macOS | Eine im letzten Moment von einem zweiten Prozess angelegte Datei wurde ersetzt | Name wird zuerst exklusiv reserviert, dann der eigene Platzhalter ersetzt | Kurzzeitig ist eine leere Datei sichtbar; nach einem Abbruch genau dann bleibt sie liegen (`init --force` räumt auf) |
| M1-R04 zusammengehörige Lesezugriffe | ja | Export mit Eintrag in Version 1 neben Revision 2; Liste mit Tags der neueren Version | Eine Lesetransaktion für `show`, `list`, `search`, `history` und `export` | `doctor` prüft weiterhin Schritt für Schritt |

Kein Befund war nicht reproduzierbar. Architektur und Schema sind unverändert.

## 3. Umgesetzter Funktionsumfang

| Bereich | Umsetzung |
|---|---|
| Datenbank | SQLite, eine Datei je Projekt: `<Datenverzeichnis>/projects/<slug>/memory.db`. Schema v1 eingefroren (`schema/v1.sql`), Migrationsliste, Datenbanken neuerer Versionen werden abgelehnt. WAL-Modus, Fremdschlüssel aktiv |
| Datenmodelle | `Project`, `Entry`, `SearchHit`, `Check` als unveränderliche Datenklassen; 9 Eintragsarten mit eigenen Statuswerten; Grenzwerte zentral in `models.py` |
| Projektverwaltung | `init` (mit `--name`, `--description`, `--force`), `projects` |
| Einträge speichern und abrufen | `add`, `show`, `list` (Filter nach Art, Status, Tags), `update`, `delete` (weich), `restore`. Jede Änderung schreibt in einer Transaktion: Eintrag, vollständigen Revisionsstand, Ereignis im Audit-Log |
| Suche | `search`: FTS5 mit bm25-Rangfolge; LIKE-Ersatz für Projekte ohne Index. Suchbegriffe sind immer wörtlicher Text |
| CLI | 13 Kommandos, `--json`, Exit-Codes 0–6, Projekt und Autor über Option oder Umgebungsvariable |
| Export | JSON (`format_version` 1, vollständig und byte-identisch wiederholbar) und Markdown (lesbar, aktuelle Einträge) |
| Import | JSON-Export in ein **neues** Projekt; vollständige Prüfung vor dem ersten Schreibzugriff |
| Zustandsprüfung | `doctor`: Schema-Version, Integritätsprüfung, Fremdschlüssel, Suchindex gegen Datenbestand, Anzahl Einträge, Alter des letzten Schreibvorgangs; Exit-Code 1 bei Problemen |
| Automatisierte Tests | 614 Tests in 15 Dateien, siehe Abschnitt 6 |

Bewusst **nicht** in M1 (spätere Meilensteine laut Masteranweisung): Sitzungen und
Kontextpakete (M2), MCP und Tool-Anbindung (M3), Verknüpfungen, Code-Anker und Obsidian
(M4), Backup und Wiederherstellung (M5). Die Tabellen für Sitzungen, Verknüpfungen und
Anker existieren bereits und werden von Export und Import mitgeführt.

## 4. Abnahmekriterien

| ID | Kriterium | Status | Beleg |
|---|---|---|---|
| AC-M1-01 | `init` legt die Datenbank mit Schema v1 an, lehnt vorhandene Projekte ohne `--force` und ungültige Namen ab | ✅ | `tests/test_projects.py`, `tests/test_cli.py`, `tests/test_paths.py` |
| AC-M1-02 | Einträge aller 9 Arten; Art/Status geprüft; Revision und Ereignis je Änderung | ✅ | `tests/test_service.py`, `tests/test_cli.py` |
| AC-M1-03 | FTS5 mit bm25; gleiche Treffer mit LIKE-Ersatz | ✅ | `tests/test_search.py` |
| AC-M1-04 | Export deterministisch (Golden Files), `format_version`, verlustfreier Rundlauf | ✅ | `tests/test_exchange.py`, `tests/golden/` |
| AC-M1-05 | Feindliche Eingaben werden abgelehnt oder als reine Daten gespeichert | ✅ | `tests/test_hostile_input.py`, `tests/test_search.py`, `tests/test_exchange.py` |
| AC-M1-06 | Testlauf mit gesperrten Sockets | ✅ | `tests/conftest.py`, `tests/test_no_network.py` |
| AC-M1-07 | `doctor` mit Exit-Code bei Problemen | ✅ | `tests/test_doctor.py`, `tests/test_cli.py` |
| AC-M1-08 | Coverage ≥ 85 %, Ruff und mypy sauber | ✅ | 98,41 %, `docs/TEST_REPORT.md` Lauf M1-1 |
| AC-M1-09 | CI grün auf 9 Kombinationen | ✅ | Lauf 48123837640: 9/9 grün, je 581 bestanden |

## 5. Architekturentscheidungen in M1 (`docs/DECISIONS.md`)

| ADR | Entscheidung | Kern |
|---|---|---|
| 0015 | Schema v1 eingefroren, Migrationsliste, Suchindex optional | Veröffentlichte Schemadateien werden nie geändert; der FTS5-Index ist abgeleitet und neu aufbaubar |
| 0016 | Suchbegriffe sind immer wörtlicher Text | Keine Abfragesprache, kein Rohmodus; gleiche Regeln für beide Suchwege |
| 0017 | Synchrone Schreibvorgänge mit `BEGIN IMMEDIATE` und Versionsprüfung | Gleichzeitige Schreiber werden nacheinander ausgeführt; kein stiller Verlust |
| 0018 | Nichts wird überschrieben | Import nur in neue Projekte; `init --force` behält die alte Datenbank als Sicherungsdatei |

Vom Entwurf abweichend vor dem Einfrieren: Die Pfadprüfung für Code-Anker lehnt nur noch
ganze `..`-Segmente ab (OI-17), und die Form von `event_log.action` prüft die Datenbank,
den Wortschatz die Anwendung.

## 6. Tests und Sicherheitsprüfungen

| Datei | Tests | Inhalt |
|---|---|---|
| `test_schema.py` | 64 | Regeln und Trigger des Schemas, Schutz gegen `INSERT OR REPLACE`, ein Projekt je Datenbank |
| `test_paths.py` | 65 | Projektnamen, Datenverzeichnis je Betriebssystem, Pfadausbruch |
| `test_validation.py` | 68 | Texte, Art/Status, Tags, Zeitstempel, Kennungen |
| `test_projects.py` | 25 | Anlegen, Neustart mit Sicherung, defekte und neuere Datenbanken, SQLite ohne FTS5 (simuliert) |
| `test_service.py` | 46 | Einträge, Historie, Versionskonflikte, Rollback |
| `test_search.py` | 85 | Rangfolge, beide Suchwege, 26 feindliche Abfragen |
| `test_exchange.py` | 87 | Golden Files, Rundlauf, 65 manipulierte und 9 defekte Importdateien |
| `test_cli.py` | 39 | alle Kommandos, Exit-Codes, Dateien und Standardeingabe |
| `test_doctor.py` | 12 | gesunde und gestörte Datenbanken |
| `test_concurrency.py` | 2 | 4 gleichzeitige Prozesse |
| `test_no_network.py` | 16 | Socket-Sperre, Quelltextprüfung auf Netzwerk-, Prozess- und Ausführungsfunktionen |
| `test_hostile_input.py` | 49 | SQL-, Markup- und Unicode-Grenzfälle, 10-MB-Text |
| `test_package.py` | 8 | Version, keine Laufzeitabhängigkeiten |
| `test_repository_hygiene.py` | 37 | Pflichtdokumente, keine Zugangsdaten, E-Mails, Rechnerpfade, Datenbankdateien; Prüfung der gesamten Git-Historie |
| `test_review_m1.py` | 11 | Befunde der Codeprüfung M1-R01 bis M1-R04 |

Sicherheitsprüfungen im Einzelnen:

- **SQL:** ausschließlich gebundene Parameter; Texte mit SQL-Zeichen werden unverändert
  gespeichert und ändern nichts anderes.
- **Suche:** Operatoren und Platzhalter wirken in keinem der beiden Suchwege.
- **Pfade:** Projektnamen und Importinhalte können das Datenverzeichnis nicht verlassen.
- **Import:** 74 ungültige Dateien werden abgelehnt, ohne dass ein Verzeichnis oder eine
  Datei zurückbleibt; Größenbegrenzung 50 MiB.
- **Kein Netzwerk:** Der gesamte Testlauf läuft mit gesperrten Sockets; der Quelltext
  importiert keine Netzwerk-, Prozess- oder Ausführungsmodule.
- **Gespeicherte Inhalte sind Daten:** Im Markdown-Export stehen Texte in Code-Blöcken,
  die der Text nicht schließen kann; einzeilige Felder werden maskiert.
- **Unabhängige Review:** Ein zweiter Agent hat den Quelltext ohne Schreibrechte geprüft
  und acht Mängel gemeldet (Abschnitt 8). Alle sind behoben und durch Tests abgesichert.

## 7. Erstellte und geänderte Dateien

| Bereich | Dateien |
|---|---|
| Neu in `src/ai_devmemory/` | `errors.py`, `models.py`, `validation.py`, `paths.py`, `repository.py`, `projects.py`, `service.py`, `exchange.py`, `doctor.py`, `schema/v1_fts.sql` |
| Geändert in `src/ai_devmemory/` | `cli.py`, `environment.py`, `__init__.py`, `schema/__init__.py`; `schema/v1_draft.sql` → `schema/v1.sql` |
| Neu in `tests/` | `test_paths.py`, `test_validation.py`, `test_projects.py`, `test_service.py`, `test_search.py`, `test_exchange.py`, `test_cli.py`, `test_doctor.py`, `test_concurrency.py`, `test_no_network.py`, `test_hostile_input.py`, `golden/export.json`, `golden/export.md` |
| Geändert in `tests/` | `conftest.py`; `test_schema_draft.py` → `test_schema.py` |
| Dokumentation | `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/THREAT_MODEL.md`, `docs/TEST_STRATEGY.md`, `docs/TEST_REPORT.md`, `docs/ACCEPTANCE_CRITERIA.md`, `docs/PROJECT_STATUS.md`, `docs/OPEN_ISSUES.md`, dieser Bericht |
| Build und CI | `pyproject.toml` (Version), `.github/workflows/ci.yml` (Actions per Commit-SHA, Coverage-Schwelle) |

## 8. Kritische Selbstprüfung: gefundene und behobene Fehler

Alle Fehler wurden vor dem ersten Push gefunden und behoben. Keine Prüfung wurde dafür
abgeschwächt.

| Gefunden durch | Fehler | Behebung |
|---|---|---|
| Test | Nicht lesbare Datenbankdatei blieb unter Windows gesperrt und ließ sich nicht sichern | Verbindung wird bei Fehlern geschlossen |
| Test | `doctor` verglich den Suchindex nicht mit den Daten und hätte einen veralteten Index als in Ordnung gemeldet | Prüfung mit Datenabgleich |
| Test | Übergroßer Text wurde erst zeichenweise geprüft, dann abgelehnt | Längenprüfung zuerst |
| Review | Manipulierte Importdateien (Listen statt Kennungen, sehr große Zahlen, ungültige Unicode-Zeichen) führten zu Programmabbrüchen statt zu einer Fehlermeldung | Typ-, Bereichs- und Wortschatzprüfungen; Datenbankfehler werden zu Validierungsfehlern |
| Review | Revisionsstände und Ereignis-Kennungen wurden beim Import kaum geprüft | gleiche Regeln wie für Einträge |
| Review | `init --force` konnte bei einem Fehler ohne aktive Datenbank enden | neue Datenbank wird erst fertig gebaut, dann getauscht |
| Review | Bei blockiertem Checkpoint wären Daten aus dem Write-Ahead-Log in der Sicherung verloren gegangen | Begleitdateien wandern mit der Sicherung |
| Review | Zwei gleichzeitige `init`-, `import`- oder `export`-Aufrufe konnten sich überschreiben | Ablegen schlägt fehl, wenn das Ziel existiert |
| Review | Markdown-Export schrieb Titel, Kategorie und Autor unmaskiert | Maskierung |
| Review | Ein Zeitstempel in der Zukunft ließ jede Altersprüfung bestehen | wird als Fehler gemeldet |

Zwei meiner eigenen Testannahmen waren falsch und wurden korrigiert (Rangfolge ohne
Spaltengewichtung; ein zweiter berechtigter Treffer). Der Programmcode war dort richtig.

**Hinweis zur Entwicklungsumgebung:** Die Schutzsoftware des Entwicklungsrechners hat das
Schreiben einer Testdatei mit typischen Angriffszeichenketten blockiert. Der Schutz wurde
nicht umgangen; die Testdaten verwenden jetzt neutrale Platzhalter mit gleicher Prüfwirkung.

## 9. Risiken und Grenzen

| Risiko oder Grenze | Einordnung |
|---|---|
| LIKE-Ersatz nur mit abgeschaltetem Index getestet, nicht auf einem SQLite ohne FTS5 | alle CI-Rechner liefern FTS5 mit |
| FTS5 findet ganze Wörter, LIKE auch Wortteile (OI-20) | dokumentiert, getestet |
| Warnung vor Zugangsdaten kennt vier Muster und blockiert nicht | Heuristik, dokumentiert |
| Feste Wartezeit von 5 Sekunden für gleichzeitige Schreiber (OI-24) | bei Überschreitung Exit-Code 6, kein stiller Verlust |
| Sicherungsdateien von `init --force` werden nie gelöscht (OI-22) | Aufräumen in M5 |
| Keine Verschlüsselung der Datenbank (OI-09) | wie in M0 dokumentiert |

## 10. Git-Status und GitHub-Links

- Repository: https://github.com/solidvogel-create/ai-devmemory
- Branch `feature/m1-core`, Basis `main` @ `a91d5bf` (Merge von PR #1). Kein Force-Push.
- Merge nach ausdrücklicher Freigabe: lokal mit `git merge --no-ff`, Merge-Commit
  `1b2825c`, Dateistand identisch mit `d0d8000`.
- Pull Request gegen `main`: der zu diesem Branch gehörende PR (#2) in der PR-Liste des
  Repositorys; er zeigt auch die CI-Ergebnisse späterer Commits.

| Commit | Inhalt |
|---|---|
| `bf9d2c7` | Schema v1 eingefroren; Speicher-, Validierungs- und Projektschicht |
| `7e1bf33` | Einträge, Suche, Export/Import, `doctor`, CLI |
| `c28bafa` | Testsuite mit Golden Files, Nebenläufigkeit, Netzwerk-Sperre |
| `aaf252a` | Actions per Commit-SHA, Coverage-Schwelle in der CI |
| `4e378cb` | Dokumentation: ADRs 0015–0018, Architektur, Status, Testbericht, dieser Bericht |
| `d09fdff` | CI-Ergebnis des ersten Laufs in den Dokumenten festgehalten |
| `2a957d1` | Zusatzanforderungen der M0-Abnahme: Trigger, Scanner, Historienprüfung, CI einmal je Änderung |
| `297852a` | Adress-Test lässt den Wegwerf-Merge-Commit von PR-Läufen aus |
| `9c42dc9` | Tests, die die vier Befunde der Codeprüfung reproduzieren (noch ohne Korrektur) |
| `d0d8000` | Korrekturen zu M1-R01 bis M1-R04 mit Dokumentation |
| `1b2825c` | Merge von PR #2 nach `main` |

**CI-Lauf [48123837640](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48123837640)** auf `4e378cb` (Push): 9/9 Jobs erfolgreich im ersten Versuch, keine
Wiederholung.

| Betriebssystem | Python 3.11 | Python 3.12 | Python 3.13 |
|---|---|---|---|
| Ubuntu | 581 bestanden, 99,03 % | 581 bestanden, 99,03 % | 581 bestanden, 99,03 % |
| Windows | 581 bestanden, 98,55 % | 581 bestanden, 98,55 % | 581 bestanden, 98,55 % |
| macOS | 581 bestanden, 99,03 % | 581 bestanden, 99,03 % | 581 bestanden, 99,03 % |

Die Tabelle zeigt den Stand `4e378cb`. Der erste Lauf nach den Zusatzanforderungen
(48126745812 auf `2a957d1`) schlug fehl: Der neue Adress-Test meldete den Merge-Commit,
den GitHub nur für PR-Läufe erzeugt und mit der Hauptadresse des Kontos versieht. Der
Test lässt jetzt genau diesen Commit aus; die Prüfung der echten Historie ist unverändert.
Folgelauf [48130036779](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48130036779)
auf `297852a`: 9/9 Jobs erfolgreich, je 603 bestanden, Abdeckung 99,03 % (Ubuntu, macOS)
und 98,55 % (Windows). Ein macOS-Job wurde im ersten Versuch von GitHub mangels Runner
abgebrochen, bevor er startete; nur dieser Job wurde wiederholt.

Nach den Korrekturen der Codeprüfung: Lauf [48141259713](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48141259713) auf
`d0d8000` 9/9 erfolgreich, je 614 bestanden (ein macOS-Job mangels Runner wiederholt).
Nach dem Merge: Lauf [48146684943](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48146684943) auf `main` @ `1b2825c` 9/9
erfolgreich im ersten Versuch, je 614 bestanden, Abdeckung 99,05 % (Ubuntu, macOS) und
98,98 % (Windows).

SQLite-Versionen in der Matrix: 3.45.1 bis 3.50.4, alle mit FTS5.

## 11. Nächste Schritte

1. M1 ist abgenommen und gemergt.
2. M2 beginnt erst nach ausdrücklicher Freigabe: Sitzungen, Übergaben, Entscheidungslog, deterministische Kontextpakete.
