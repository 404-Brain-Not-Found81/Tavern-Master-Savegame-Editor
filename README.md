# Tavern Master – Savegame Tool

![Version](https://img.shields.io/badge/Version-1.2.0-2563eb)
![Python](https://img.shields.io/badge/Python-3.8%2B-3776ab?logo=python&logoColor=white)
![Plattform](https://img.shields.io/badge/Plattform-Windows-0078d4)
![Oberfläche](https://img.shields.io/badge/GUI-Tkinter-475569)
![Abhängigkeiten](https://img.shields.io/badge/Zusatzpakete-keine-16803c)

**Deutschsprachiger, grafischer Spielstandeditor für Tavern Master.**

Das Tavern Master Savegame Tool ermöglicht die gezielte Bearbeitung vorhandener JSON-Spielstände über eine eigenständige Desktop-Oberfläche. Finanzen, Mitarbeiter, Fähigkeiten, Getränkefässer, Warenkisten und Speisenfortschritt lassen sich ohne manuelles Editieren der JSON-Dateien anpassen. Das Tool erkennt vorhandene Spielstände automatisch, überwacht Dateiänderungen und speichert Bearbeitungen direkt im ausgewählten Spielstand.

Die Anwendung basiert ausschließlich auf Python und dessen Standardbibliothek einschließlich Tkinter/ttk. Sie benötigt weder zusätzliche Python-Pakete noch eine Datenbank oder ein Benutzerkonto. Der Schwerpunkt liegt auf der lokalen Bearbeitung von Spielständen unter Windows.

> [!IMPORTANT]
> **Vor jeder Bearbeitung eine Sicherungskopie des Spielstands erstellen.** Das Tool überschreibt die ausgewählte Originaldatei und erstellt keine automatischen Backups. Das Spiel sollte geschlossen sein oder sich im Hauptmenü befinden, ohne dass der zu bearbeitende Spielstand geladen ist.

## Inhaltsverzeichnis

- [Funktionsumfang](#funktionsumfang)
- [Systemvoraussetzungen](#systemvoraussetzungen)
- [Installation und Start](#installation-und-start)
- [Bedienung](#bedienung)
- [Mitarbeiter und Fähigkeiten](#mitarbeiter-und-fähigkeiten)
- [Technische Architektur](#technische-architektur)
- [Datensicherheit und Einschränkungen](#datensicherheit-und-einschränkungen)
- [Fehlerbehebung](#fehlerbehebung)
- [Projektstruktur](#projektstruktur)
- [Kompatibilität und Teststatus](#kompatibilität-und-teststatus)
- [Versionshistorie](#versionshistorie)
- [Lizenz und Projektstatus](#lizenz-und-projektstatus)

## Funktionsumfang

| Bereich | Funktion | Auswirkung auf den Spielstand |
| :--- | :--- | :--- |
| Finanzen | Geldcheat | Setzt den Geldstand auf **9.999.999**. |
| Mitarbeiter | Höchstlevel | Setzt reguläre Mitarbeiter auf Stufe 10 und berücksichtigt die implementierten Aufstiegsboni. |
| Mitarbeiter | Mindestlevel | Setzt Level auf Stufe 1 und Erfahrung (XP) auf 0. |
| Mitarbeiter | Skills | Setzt jeden vorhandenen Skill auf seinen jeweiligen Maximalwert. |
| Mitarbeiter | Gehalt | Einheitliches Tagesgehalt von 0 bis 1.000.000, einschließlich Wachen. |
| Mitarbeiter | Fähigkeiten | Individuelle, typabhängige Auswahl sowie Sammelauswahl und -abwahl. |
| Getränkefässer | Auffüllen | Erweitert Kapazität und Füllstand aller erkannten Fässer auf 99.999. |
| Getränkefässer | Leeren | Entnimmt je Fass bis zu 1.000 oder 2.000 Einheiten; die Kapazität bleibt bestehen. |
| Warenkisten | Auffüllen | Erweitert Kapazität und Bestand jedes Warenfachs auf 99.999. |
| Warenkisten | Leeren | Entnimmt je Warenfach bis zu 1.000 Einheiten; die Kapazität bleibt bestehen. |
| Speisen | Sternzahl | Setzt alle erfassten Speisen auf 1 bis 5 Sterne und setzt gespeicherte Speisen-XP zurück. |

### Spielstandverwaltung

- Automatische Erkennung von Tavern-Master-JSON-Spielständen und Anzeige der Dateinamen und Änderungszeiten.
- Übersicht über Tavernennamen, Geld, Mitarbeiter, Wachen, Fässer, Warenkisten, Speisen auf Maximalstufe und Savegame-Version.
- Separate Funktionsreiter mit Bestands- und Fortschrittsübersichten.
- Automatische Aktualisierung der Spielstandliste und Neuladen extern geänderter ausgewählter Dateien.
- Manuelles erneutes Scannen des aktiven Verzeichnisses und Neuladen der Fähigkeitenliste.
- Dynamische Verarbeitung der vorhandenen Datensätze anstelle fest vorgegebener Mitarbeiter- oder Inventarlisten.
- Statusmeldungen, Fortschrittsanzeige und Fehlerdialoge.

## Systemvoraussetzungen

| Komponente | Anforderung |
| :--- | :--- |
| Betriebssystem | Windows (Zielplattform der BAT-Startdatei) |
| Python | Python 3.8 oder neuer gemäß Startdatei; eine unterstützte Python-Version wird empfohlen |
| GUI-Bibliothek | Tkinter/ttk mit Tcl/Tk |
| Zusatzpakete | Keine; keine `pip install`-Installation erforderlich |
| Spielstand | Vorhandene Tavern-Master-JSON-Datei mit unterstützter Datenstruktur |
| Dateizugriff | Lese- und Schreibberechtigung im Spielstandverzeichnis |
| Anzeige | Anwendungsfenster mit Mindestgröße 1120 × 700 Pixel |

Python kann über [python.org/downloads](https://www.python.org/downloads/) bezogen werden. Bei der Windows-Installation muss die Tcl/Tk-Komponente verfügbar sein. Die Option zur Aufnahme von Python in `PATH` erleichtert den direkten Start.

## Installation und Start

### 1. Projekt herunterladen

Auf GitHub das Repository über **Code → Download ZIP** herunterladen oder das bereitgestellte Projektarchiv verwenden. Das Archiv vollständig entpacken; die BAT-Datei und beide Python-Dateien müssen im selben Ordner bleiben.

### 2. Python installieren und prüfen

Falls Python noch nicht installiert ist, die Windows-Installation von Python einschließlich Tcl/Tk durchführen. In der Eingabeaufforderung kann die Installation geprüft werden:

```bat
py -3 --version
py -3 -m tkinter
```

Der zweite Befehl öffnet ein Tkinter-Testfenster. Ist der Python-Launcher `py` nicht verfügbar, können stattdessen `python --version` und `python -m tkinter` verwendet werden.

### 3. Spielstandverzeichnis und Backup

Der im Tool hinterlegte Windows-Standardpfad lautet:

```text
%USERPROFILE%\AppData\LocalLow\Untitled Studio\Tavern Master\CustomSave
```

Diesen Pfad in die Adresszeile des Windows-Explorers einfügen. Vor der ersten Bearbeitung alle relevanten JSON-Spielstände in einen separaten Sicherungsordner kopieren.

### 4. Installationsvariante wählen

| Variante | Vorgehensweise |
| :--- | :--- |
| Separater Tool-Ordner (empfohlen) | Projekt in einem eigenen Ordner entpacken. Wenn dort keine erkannten Spielstände liegen und der Standardpfad existiert, verwendet das Tool automatisch den Standardpfad des Spiels. |
| Direkt im Spielstandordner | Projektdateien in `CustomSave` kopieren. Das Tool bevorzugt seinen eigenen Ordner, wenn dort erkannte Spielstände vorhanden sind. |
| Arbeitskopien | Projektdateien und Kopien der zu bearbeitenden JSON-Spielstände in einen separaten Ordner legen. So lassen sich Änderungen zunächst an Kopien ausprobieren. |

Sind im Tool-Ordner keine erkannten Spielstände vorhanden und existiert auch der Standardpfad nicht, bleibt der Tool-Ordner aktiv. Das tatsächlich verwendete Verzeichnis wird oben im Anwendungsfenster angezeigt. Es wird beim Programmstart bestimmt; ein grafischer Ordnerauswahldialog ist nicht implementiert.

### 5. Anwendung starten

`TavernMasterSaveTool.bat` per Doppelklick ausführen. Die Startdatei prüft Python und Tkinter und nutzt nach Möglichkeit einen Start ohne Konsolenfenster.

Alternativ im Projektordner über die Eingabeaufforderung starten:

```bat
py -3 TavernMasterSaveTool.py
```

Falls `py` nicht verfügbar ist:

```bat
python TavernMasterSaveTool.py
```

Eine separate EXE-Datei oder ein Installationsprogramm ist nicht Bestandteil des Projekts.

## Bedienung

1. Spielstand sichern und Tavern Master schließen oder ins Hauptmenü zurückkehren.
2. Tool starten und das oben angezeigte Verzeichnis kontrollieren.
3. Links in der Spielstandliste die gewünschte JSON-Datei auswählen.
4. Die angezeigten Informationen prüfen und den passenden Reiter öffnen: **Geld**, **Mitarbeiter**, **Getränkefässer**, **Warenkisten** oder **Speisen**.
5. Gewünschte Aktion ausführen und die Statusmeldung kontrollieren. Die Aktion lädt den Spielstand erneut, verändert die betreffenden Daten und speichert ihn unmittelbar.
6. Den bearbeiteten Spielstand in Tavern Master neu laden.

> [!NOTE]
> Die Checkboxen im Bereich **Mitarbeiter → Option 4 – Fähigkeiten anpassen** werden erst mit **Fähigkeiten speichern** übernommen. Die Buttons zur Sammelauswahl oder -abwahl allein speichern noch nichts.

### Speisenfortschritt

Im Reiter **Speisen** die gewünschte Sternzahl von 1 bis 5 auswählen (Voreinstellung: 5) und **Alle Speisen auf gewählte Sternzahl setzen** anklicken. Die vorhandenen Level-Einträge werden auf die gewählte Sternzahl gesetzt; die vorhandenen, zugeordneten XP-Einträge werden auf 0 gesetzt. Die Übersicht zeigt anschließend die aktualisierten Sterne und Fortschrittswerte.

## Mitarbeiter und Fähigkeiten

### Level, Skills und Gehalt

Das Spiel speichert Mitarbeiterlevel 0-basiert: `Level = 0` entspricht Stufe 1, `Level = 9` entspricht Stufe 10.

**Auf Stufe 10 setzen:** Bei Mitarbeitern unterhalb des Maximums setzt das Tool die XP auf 0, vergibt je gewonnener Stufe einen freien Skillpunkt, erhöht das Gehalt um 7 und die Stimmung um 35 (maximal 100). Bei verfügbaren typabhängigen Fähigkeiten wird eine zufällige Zusatzfähigkeit vergeben; bereits vorhandene Fähigkeiten und „Doppelte Erfahrung“ sind davon ausgeschlossen. Mitarbeiter auf Stufe 10 erhalten keine erneuten Aufstiegsboni.

**Auf Stufe 1 setzen:** Setzt ausschließlich Level und XP zurück. Gehalt, Stimmung, freie und verteilte Skillpunkte sowie Fähigkeiten bleiben erhalten. Frühere Beförderungen lassen sich damit nicht vollständig rückgängig machen.

**Skills maximieren:** Jeder vorhandene Skill wird auf seinen gespeicherten `MaxPoints`-Wert gesetzt. Beispiele aus der ursprünglichen Projektdokumentation:

| Mitarbeitertyp | Beispielhafte Skill-Maxima |
| :--- | :--- |
| Kellnerin | Getränke 5 (mit Fähigkeit 8), Tempo leer 7, Tempo tragend 7, Treppen 4, Trinkgeld 3 |
| Barkeeper | Getränke 6 (mit Fähigkeit 8), Tempo leer 7, Tempo tragend 7, Zapftempo 6 |
| Koch | Tempo 7, Desserts 6, Hauptgerichte 6, Suppen 6 |
| Forscher | Tempo 7, Lesetempo 7 |
| Brauereiarbeiter | Tempo leer 7, Tempo tragend 7, Treppen 4, Brauereibonus 5 |

**Gehalt:** Eine ganze Zahl zwischen 0 und 1.000.000 eingeben. Die Aktion setzt das Gehalt und das Gehalt zu Tagesbeginn für reguläre Mitarbeiter und Wachen.

### Typabhängige Fähigkeiten

| Mitarbeitertyp | Auswählbare Fähigkeiten |
| :--- | :--- |
| Kellnerin | +1 Trinkgeld je Getränk; +5 Trinkgeld je Speise; Putzen senkt Stimmung nicht; Trägt 8 Getränke; Stimmung sinkt 20 % langsamer; Doppelte Erfahrung; Berühmt |
| Barkeeper | Trägt 8 Getränke; Stimmung sinkt 20 % langsamer; Doppelte Erfahrung; Berühmt |
| Koch | Kein Tempoverlust beim Tragen; Stimmung sinkt 20 % langsamer; Doppelte Erfahrung; Berühmt; +2 Münzen je Suppe, Dessert bzw. Hauptgericht (jeweils separat) |
| Forscher | Stimmung sinkt 20 % langsamer; Doppelte Erfahrung; Berühmt |
| Brauereiarbeiter | Stimmung sinkt 20 % langsamer; Doppelte Erfahrung; Berühmt; Kein Tempoverlust beim Tragen |

- **Trägt 8 Getränke:** Passt das Getränke-Tragelimit an. Beim Entfernen der Fähigkeit wird ein Limit von 8 auf den Grundwert 5 bzw. 6 zurückgesetzt; überzählige verteilte Punkte werden als freie Skillpunkte gutgeschrieben.
- **Alle auswählen:** Markiert sämtliche angebotenen Fähigkeiten für alle angezeigten Mitarbeiter. Nicht auswählbare vorhandene Altfähigkeiten werden beim Speichern beibehalten.
- **Alle abwählen:** Entfernt alle Markierungen. Beim anschließenden Speichern werden auch nicht auswählbare Altfähigkeiten entfernt; zuvor erneut markierte Fähigkeiten bleiben ausgewählt.
- **Fähigkeiten speichern:** Gleicht die Auswahl anhand von Mitarbeiter-ID und Typ mit dem frisch geladenen Spielstand ab. Nicht mehr vorhandene Mitarbeiter werden übersprungen und gemeldet. Neu hinzugekommene Mitarbeiter ohne Auswahl werden durch diesen Speichervorgang nicht bearbeitet; hierfür die Liste neu laden.

## Technische Architektur

| Schicht | Umsetzung |
| :--- | :--- |
| Windows-Start | BAT-Datei mit Prüfung von Python und Tkinter; Verwendung von `pyw` bzw. `pythonw`, sofern verfügbar |
| Präsentation | Tkinter/ttk, getrennte Reiter, Tabellen, Checkboxen und Statusanzeige |
| Anwendungslogik | Python-Funktionen für Spielstanderkennung, Validierung, Bearbeitung und Ansichtsaufbereitung |
| Dateiformat | Kompaktes JSON in UTF-8; vorhandene BOM und abschließende Leerzeichen/Zeilenenden bleiben erhalten |
| Dateizugriff | Erneutes Laden vor jeder Aktion, Schreiben in eine temporäre Datei und Ersetzen der Originaldatei mit anschließender Inhaltskontrolle |
| Überwachung | Prüfung der JSON-Dateinamen sowie Änderungszeit und Größe des ausgewählten Spielstands im Intervall von etwa 1,5 Sekunden, sofern keine Aktion läuft |
| Hintergrundverarbeitung | Laden und Bearbeiten/Speichern über Worker-Thread und Queue zur Entlastung der GUI |
| Persistenz | Direkter Zugriff auf die Spielstanddateien, ohne Datenbank, persistenten Cache oder Index |

Die schnelle Spielstanderkennung untersucht die ersten 4.096 Bytes auf den Schlüssel `LatestSaveFileVersion`. Das vollständige Laden prüft anschließend die JSON-Struktur und das Vorhandensein von `TavernModelBase`. Dies ist keine umfassende Schema- oder Versionsvalidierung.

Für die Speisenanzeige werden sortierte Level- und XP-Einträge direkt abgeglichen. Der normale GUI-Start unterbindet das Anlegen von Python-Bytecode-Cachedateien für importierte Projektmodule im Tool-Ordner.

## Datensicherheit und Einschränkungen

> [!WARNING]
> Die Verwendung erfolgt an eigenen Spielständen. Es existiert keine integrierte Rückgängig-Funktion und keine automatische Datensicherung. Ein atomarer Dateiaustausch ersetzt kein Backup.

- Ein noch im Spiel geladener Spielstand kann beim nächsten Speichern durch Tavern Master überschrieben werden. Das Tool verfügt über keine gemeinsame Dateisperre mit dem Spiel; parallele Schreibvorgänge sind zu vermeiden.
- Die temporäre Speicherung (`.tmst-tmp`) mit anschließendem Dateiaustausch und Inhaltsvergleich reduziert das Risiko unvollständiger Schreibvorgänge. Eine fehlgeschlagene Kontrolle stellt die ursprüngliche Datei nicht automatisch wieder her.
- JSON wird vollständig neu serialisiert. BOM und abschließende Leerzeichen/Zeilenenden werden erhalten, jedoch nicht die ursprüngliche Einrückung oder jede textuelle Darstellung. Unbeteiligte Daten sollen inhaltlich erhalten bleiben; insbesondere bei abweichenden oder unvollständigen Datenstrukturen ist dies nicht umfassend garantiert.
- Brauerei- und Flaschenregalbestände werden von den Fassfunktionen nicht erfasst.
- Die Piratenmannschaft wird laut ursprünglicher Projektdokumentation nicht von den Mitarbeiterfunktionen einschließlich Gehalt erfasst. Piratenspeisen können dagegen über vorhandene Speisendaten verarbeitet werden.
- Die Sammelauswahl kann mehr Fähigkeiten vergeben, als im regulären Spielverlauf üblich sind (laut Projektdokumentation normalerweise höchstens zwei).
- Fähigkeiten- und Speisennamen sind projektspezifische deutsche Bezeichnungen, keine garantierten Originalübersetzungen des Spiels.
- Neue Spielversionen können andere JSON-Strukturen verwenden. Eine universelle Versions- oder DLC-Kompatibilität ist nicht zugesichert.

## Fehlerbehebung

| Problem | Lösung |
| :--- | :--- |
| BAT meldet fehlendes Python oder Tkinter | Python 3.8+ inklusive Tcl/Tk installieren; `py -3 -m tkinter` oder `python -m tkinter` prüfen. |
| Keine Spielstände gefunden | Aktives Verzeichnis im Fenster kontrollieren, vorhandene `.json`-Dateien prüfen und „Ordner neu scannen“ nutzen. Nur Dateien mit erkennbarer Tavern-Master-Kennung werden gelistet. |
| Falsches Verzeichnis | Tool schließen und prüfen, ob sich erkannte Spielstände im Tool-Ordner befinden; diese haben Vorrang. Anschließend neu starten. |
| Datei kann nicht gespeichert werden | Spiel schließen, Schreibrechte und Dateisperren prüfen. Vor einem erneuten Versuch Backup und aktuellen Dateiinhalt kontrollieren. |
| Änderungen erscheinen nicht im Spiel | Den bearbeiteten Spielstand neu laden. Ein bereits geladener Spielstand kann Änderungen überschreiben. |
| Fähigkeiten wurden nicht übernommen | „Fähigkeiten speichern“ anklicken; bei neu hinzugekommenen Mitarbeitern zunächst die Liste neu laden. |
| Anwendung startet nicht sichtbar | Direktstart über die Eingabeaufforderung verwenden, um mögliche Fehlermeldungen zu sehen. |
| Spielstand funktioniert nach Bearbeitung nicht | Tool und Spiel schließen, die gesicherte Originaldatei wiederherstellen und die Spielstandkompatibilität prüfen. |

Bei einer Fehlermeldung im GitHub-Issue-Bereich möglichst Tool-Version, Python-Version, Betriebssystem, angezeigte Savegame-Version, ausgeführte Aktion und den genauen Fehlertext angeben. Persönliche Dateipfade oder vollständige Spielstände nicht ungeprüft veröffentlichen.

## Projektstruktur

```text
TavernMasterSaveTool/
├── TavernMasterSaveTool.bat   # Windows-Startdatei
├── TavernMasterSaveTool.py    # Grafische Oberfläche
├── tm_savegame.py             # Savegame- und Bearbeitungslogik
├── README.md                  # Projektdokumentation
└── GITHUB_DESCRIPTION.md      # GitHub-Summary und Repository-Beschreibung
```

## Kompatibilität und Teststatus

Aktuelle Programmversion: **1.2.0** (31.10.2026). Dokumentationsstand: **07.12.2026**.

| Prüfung | Ergebnis |
| :--- | :--- |
| Python-3.8-Syntax der beiden Python-Dateien | Erfolgreich (AST-Syntaxprüfung; kein Laufzeittest unter Python 3.8) |
| Geld, Level, Skills, Gehalt, Fähigkeiten, Fässer und Warenkisten | Erfolgreich mit künstlichen JSON-Testdaten |
| Speisenstufen 1–5 und ungültige Eingaben | Erfolgreich mit künstlichen JSON-Testdaten |
| Spielstanderkennung, Speichern, erneutes Laden, BOM und CRLF | Erfolgreich mit künstlichen JSON-Testdaten |
| Tkinter-Start, Spielstandauswahl und Speisenaktion | Erfolgreich unter Linux, Python 3.13.5, Tk 8.6, virtuellem X-Display (Xvfb) |
| Windows-BAT-Start und Test mit dem laufenden Spiel | Nicht in der aktuellen Prüfumgebung durchgeführt |

Die ursprüngliche Projektdokumentation nennt Tests der Version 1.0.0 mit Savegame-Version 24 unter Linux (Python 3.12, Tk 8.6). Für die Versionen 1.1.0 und 1.2.0 sind dort weitere Syntax- und Funktionstests mit künstlichen Daten beschrieben. Im bereitgestellten Archiv waren keine echten Spielstände enthalten; die aktuelle Prüfung ersetzt deshalb keinen Kompatibilitätstest mit Tavern Master unter Windows.

## Versionshistorie

| Version | Datum | Änderungen |
| :--- | :--- | :--- |
| **1.2.0** | 31.10.2026 | Frei wählbare Speisenstufe von 1 bis 5 Sternen; neues Auswahlfeld und Aktionsbutton; bisherige 5-Sterne-Funktion bleibt erhalten. |
| 1.1.0 | 31.10.2026 | Sammelauswahl und -abwahl für Fähigkeiten, Rücksetzung auf Stufe 1, Leeren der Warenkisten um 1.000 je Produkt, optimierte Speisenanzeige, ergänzte BAT-Startdatei. |
| 1.0.0 | 24.10.2026 | Erstversion mit GUI, Spielstanderkennung und -überwachung, Geldcheat, Mitarbeiterbearbeitung, Fass- und Warenverwaltung sowie Speisenfortschritt. |

Die Überarbeitung der Dokumentation vom 07.12.2026 ändert weder den Programmcode noch die Programmversion.

## Lizenz und Projektstatus

Das Tool ist ein separates Hilfsprogramm zur Bearbeitung von Tavern-Master-Spielständen. Es enthält keine Lizenzdatei; eine konkrete Open-Source-Lizenz wurde im bereitgestellten Projekt nicht festgelegt. Eine Lizenzentscheidung bleibt dem Rechteinhaber vorbehalten.

Tavern Master und die zugehörigen Spielinhalte gehören ihren jeweiligen Rechteinhabern. Dieses Projekt ist nicht Bestandteil des Spiels.
