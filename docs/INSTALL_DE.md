# Installation auf DSM 7.2 (DS723+)

Diese Anleitung beschreibt den vollständigen Weg über die DSM-Oberfläche.
Für Installation, Einrichtung und Betrieb sind **keine SSH-, Python- oder
pip-Befehle** erforderlich.

## 1. SynoCommunity-Paketquelle hinzufügen

1. DSM öffnen → **Package Center**.
2. **Einstellungen** → **Paketquellen** → **Hinzufügen**.
3. Name: `SynoCommunity`
4. Ort: `https://packages.synocommunity.com/`
5. Speichern. Die Quelle wird für die Python-3.13-Laufzeit benötigt, weil
   Synology selbst kein Python 3.13 für DSM 7.2 bereitstellt.

## 2. Paket installieren

1. Die Datei `OnlyFansDL-r1000-dsm72_2.10.0-15.spk` aus dem Release herunterladen.
2. Package Center → **Manuell installieren** → Datei auswählen.
3. DSM zeigt die Abhängigkeit **Python 3.13** an und installiert sie
   automatisch aus der SynoCommunity-Quelle.
4. Im Installationsdialog das **Web-Passwort** (mindestens 10 Zeichen) zweimal
   eingeben. Es gilt nur für die OnlyFans-DL-Oberfläche, nicht für DSM.
5. Installation abschließen.

Falls die Installation mit „Python 3.13 nicht gefunden“ abbricht:

- Prüfen, ob die SynoCommunity-Quelle korrekt ist.
- `Python 3.13` im Package Center suchen und zuerst installieren.
- Danach das OnlyFans-DL-Paket erneut installieren.

## 3. Oberfläche öffnen

Nach der Installation **OnlyFans DL** im DSM-Hauptmenü öffnen oder im Package
Center auf **Öffnen** klicken. Es erscheint als Fenster auf dem DSM-Desktop.
DSM-Administratoren werden automatisch angemeldet, alle anderen nutzen das im
Wizard gesetzte Passwort. Fenster schliessen stoppt keine Downloads.

Eine eigene Browser-Adresse gibt es nicht. Der Dienst lauscht nur auf
`127.0.0.1` und ist über DSMs Webserver erreichbar; die Oberfläche öffnet sich
also im DSM-Fenster und sonst nirgends. Funktioniert das Fenster nicht: Paket im
Package Center neu starten und `/var/packages/OnlyFansDL/var/logs/service.log`
prüfen; der Loopback-Port **8765** wird weiter genutzt und das Protokoll meldet
„cannot bind“, wenn ein anderes Programm ihn belegt.

## 4. Downloadordner auswählen

1. Das Paket erstellt **keine** Freigaben. In DSM **Systemsteuerung → Gemeinsamer
   Ordner → gewünschte Freigabe → Bearbeiten → Berechtigungen** öffnen.
2. Auf **Systeminterner Benutzer** wechseln und `sc-onlyfansdl` für genau diese
   Freigabe **Lesen/Schreiben** erlauben. Keine Administratorgruppe verwenden.
3. In der App **Einstellungen → Bibliothekspfad → Durchsuchen**, einen bestehenden
   Ordner wählen und **Pfad speichern**. Auch nach dem Upgrade muss der Pfad
   einmal ausdrücklich bestätigt werden. Vorher laufen keine Downloads/Zeitpläne.
4. Derselbe gespeicherte Pfad gilt für **Downloads**, **Bibliothek** und Zeitplan.
   Ein alter Zielpfad in Zeitplaneinstellungen wird nicht weiterverwendet.
   Ein bestehender Ordner wird nicht umbenannt oder geleert; `.ofdl.sqlite3`,
   `.part`-Dateien und die vorhandene Struktur bleiben unverändert.

Neue Unterordner können im Dialog mit **Anlegen** und ausdrücklicher Bestätigung
erstellt werden. Nur ein existierender Ordner kann als Bibliothek gespeichert
werden. Während eines Auftrags ist ein Wechsel gesperrt.

### Unerwünschte Freigaben aus älteren Versionen entfernen

Das Update löscht weder `/volume1/OnlyFans` noch `/volume1/OnlyFansDL`.
Falls unerwünscht: Inhalt prüfen/sichern, altes Paket stoppen, aktualisieren und
unter **DSM → Systemsteuerung → Gemeinsamer Ordner** die jeweiligen Freigaben
selbst löschen. **Löschen entfernt auch enthaltene Dateien.** Alte nicht mehr
benötigte Berechtigungen für `sc-onlyfansdl` ebenfalls in DSM entfernen.

## 5. OnlyFans-Sitzung importieren

1. Im eingeloggten Browser auf `onlyfans.com` eine Anfrage an
   `https://onlyfans.com/api2/v2/...` kopieren:
   - Chrome/Edge: Entwicklerwerkzeuge → Netzwerk → Anfrage → **Copy as cURL (bash)**
   - oder HAR/JSON/Header aus einem API-Request.
2. In der OnlyFans-DL-Oberfläche → **Sitzung** den Text einfügen oder eine eigene
   HAR/JSON/cURL-Datei auswählen. Dateiauswahl allein überträgt nichts zum NAS.
3. **Importieren** klicken. Die Oberfläche zeigt die Konto-ID.
4. **Sitzung testen** klicken. Erst nach erfolgreichem Test zeigt der Status
   **Verbunden**. Der Test ist ein eigener Worker-Auftrag und beendet sich
   danach.
5. Bei Fehlern: frische Anfrage aus dem normalen Browser kopieren, gleiche
   Netzwerkverbindung verwenden, Uhrzeit des NAS prüfen.

Die Sitzung wird unter
`/var/packages/OnlyFansDL/var/data/session.json` mit Dateirechten `0600`
gespeichert. Sie erscheint nicht in Einstellungen, Auftragsdaten oder
Protokollen.

Passwort und Zwei-Faktor-Code nur auf OnlyFans eingeben, nicht in dieser App.
Exporte enthalten Zugangsdaten: nicht teilen und nach dem Import löschen.
Ein eingebettetes Login kann wegen Browser-Isolation nicht automatisch
übernommen werden. Siehe [DSM-Integration](DSM_INTEGRATION.md).

## 6. Creator und Download

- **Alle aktiven Abonnements** aktivieren, oder
- **Abonnements laden** und einzelne Creator ankreuzen, oder
- Namen/Profil-URLs manuell eingeben.
- Kategorien (Posts, Archiviert, Stories, Nachrichten, Gekauft), Dateitypen
  (Fotos, Videos, Audio) und Optionen (Alben, Kategorie-Unterordner, Vorschau)
  auswählen.
- **Download starten**.
- Unter **Übersicht** laufen Fortschritt, Statistik und Ereignisse. **Pause**
  hält den Auftrag an; **Abbrechen** beendet ihn, fertige Dateien bleiben
  erhalten.
- **Nur suchen (Scan)** schreibt kein Medium, sondern zeigt die geplanten
  Dateien im Ereignisprotokoll.

Es läuft immer höchstens ein Auftrag. Ein zweiter Start wird mit einem Hinweis
abgelehnt.

## 7. Zeitplan

Reiter **Einstellungen**:

- **Täglicher Download automatisch starten** aktivieren.
- Uhrzeit in NAS-Zeit wählen.
- **Zeitplan speichern**.

Der Zeitplan verwendet die zuletzt gespeicherten Download-Einstellungen. Ein
verpasster Lauf wird am selben Tag nachgeholt, wenn der Dienst läuft. Ohne
Sitzung oder bei laufendem Auftrag wird nicht gestartet.

## 8. Bibliothek und Manifest

Reiter **Bibliothek** zeigt:

- den gewählten Ordner,
- ob `.ofdl.sqlite3` vorhanden ist,
- Anzahl und Größe der manifestierten Dateien,
- freien Speicher.

Die Zahlen kommen aus dem Manifest, nicht aus einem vollständigen Dateiscan.
Bei rund 80.000 Dateien bleibt die Oberfläche dadurch schnell und
speicherschonend. Der erste Lauf nach einer Übernahme kann länger dauern, weil
die Engine alte Layouts einmalig prüft; spätere Läufe nutzen exakte Pfade und
das Manifest.

## Free & Trials / kostenlose Wiederanmeldung

Der Tab **Free & Trials** kann aktive/abgelaufene Abonnements und ausdrücklich
angegebene Profile lesend nach Angeboten durchsuchen. **Angebote suchen** führt
keine Anmeldungen aus. Für kostenlose Wiederanmeldungen nur gewünschte Profile
in die Freigabeliste schreiben, Hinweis bestätigen und jetzt prüfen/anmelden
oder die tägliche NAS-Uhrzeit speichern. Standard ist deaktiviert.

Trial- und kostenpflichtige Profile werden nie automatisch angenommen. Trials
können später kostenpflichtig verlängert werden; bitte auf OnlyFans prüfen.
Auch bei kostenlosen Profilen kann eine Preisänderung zwischen Prüfung und
Serverantwort nicht vollständig ausgeschlossen werden. Unklare POST-Ergebnisse
werden am selben Tag nicht wiederholt. Kontowechsel deaktiviert die Automatik.

## 9. Update

1. Neue `.spk` aus dem Release herunterladen.
2. Package Center → Manuell installieren.
3. DSM erkennt das Upgrade. Einstellungen, Sitzung, venv und Downloads bleiben
   erhalten; die Wheels werden bei Bedarf nachinstalliert.
4. Das Web-Passwort bleibt unverändert.
5. Vor dem Upgrade legt das Paket eine private Sicherung unter
   `/var/packages/OnlyFansDL/var/backups` an. Die neue Version stellt sie nur
   wieder her, wenn `control.sqlite3` oder `session.json` fehlt oder beschädigt
   ist. Gültige Daten werden nie überschrieben. Die letzten fünf Sicherungen
   bleiben erhalten; beim Deinstallieren werden sie entfernt.
6. Bibliothekspfad, Zeitplan, Proxy, Free-Resub-Einstellungen und die
   importierte Sitzung sind Teil der Sicherung. Mediendateien werden nicht
   kopiert.

Es gibt derzeit **keine automatische Aktualisierung von GitHub** und keine
eigene DSM-Paketquelle. Ein eventuell sichtbarer DSM-Schalter legt diese
Verbindung nicht selbst an. Release-SPK manuell installieren.

## 10. Deinstallation

Package Center → OnlyFans DL → Deinstallieren.

Entfernt werden die privaten Steuerdaten, die venv und die Protokolle.
**Nicht** entfernt werden die Freigaben `OnlyFansDL`/`OnlyFans` und alle
heruntergeladenen Dateien. Ein späteres Neuinstallieren findet die Bibliothek
wieder, wenn derselbe Ordner ausgewählt wird.

## Fehlerbehebung

| Symptom | Ursache / Lösung |
| --- | --- |
| „Python 3.13 wurde nicht gefunden“ | SynoCommunity-Quelle fehlt oder `python313` ist nicht installiert. Quelle prüfen, Python 3.13 installieren, Paket erneut installieren. |
| Paket startet nicht | Package Center → Protokoll ansehen; zusätzlich `/var/packages/OnlyFansDL/var/logs/service.log` (nur mit SSH/File Station lesbar). Häufig: Loopback-Port 8765 belegt. |
| Anmeldung funktioniert nicht | Das Passwort der **Erstinstallation** verwenden. Ein Upgrade behält das bestehende Passwort; sein Wizard setzt ein neues, wenn die Felder ausgefüllt sind (beide Felder leer lassen, um es zu behalten). Bei vergessenem Passwort Paket deinstallieren und neu installieren (Downloads bleiben erhalten) oder die Steuerdaten zurücksetzen. |
| „Verbindung wird wiederhergestellt …“ oben | 2.8.0-9 zeigt den fehlerhaften Teilbereich/HTTP-Status im gelben/roten Banner. Paket einmal neu starten, Seite hart neu laden (Strg+F5) und die Banner-Meldung zur Diagnose verwenden. Ein einzelner Teilfehler nimmt nicht mehr die ganze Oberfläche offline. |
| „Keine Sitzung eingerichtet“ | Unter **Sitzung** importieren und testen. |
| Sitzungstest schlägt fehl | Anfrage von `onlyfans.com/api2/v2/` kopieren, nicht von einer anderen Seite. Session kann an Netz/IP gebunden sein; im gleichen Netz wie der Browser testen. Cloudflare-Anfragen werden nicht umgangen. |
| „Paket benötigt root-Rechte“ / Administratorwarnung | Alte Versionen 2.8.0-1/2.8.0-2 ersetzen. 2.8.0-9 nutzt das SynoCommunity-Privileg-Muster ohne root-/Administratorgruppen-Rechte. Bei weiterer Warnung exakte DSM-Version und Meldung melden. |
| Downloadordner nicht beschreibbar | In DSM dem Systeminternen Benutzer `sc-onlyfansdl` Lesen/Schreiben nur für die gewünschte Freigabe erlauben; dann den vorhandenen Pfad unter Einstellungen speichern. |
| Kein DSM-Menüeintrag | Paket neu starten; `reloadui` wird beim Installieren gesetzt. Eine eigene Browser-Adresse gibt es nicht. |
| Ersteinrichtung erscheint, jedes Speichern wird abgelehnt | Es wurde nie ein Web-Passwort gesetzt: `install.sh` legt eines nur an, wenn das Passwortfeld im Installations-Wizard ausgefüllt wurde, und installiert sonst ohne. OnlyFans DL im DSM-Hauptmenü öffnen: im Desktop-Fenster liefert der Frame das Einmal-Ticket, das das erste Passwort braucht. Woanders geöffnet sagt die Seite selbst, dass die Ersteinrichtung das DSM-Fenster braucht. |
| Viele Dateien, langsamer erster Lauf | Erwartet bei Altlayouts; Folgeläufe nutzen das Manifest. Keine Medien werden dauerhaft im Steuerdienst gehalten. |

## Sicherheitshinweis

Die Oberfläche ist nur über DSMs eigenen Webserver erreichbar; der Dienst bindet
`127.0.0.1` und öffnet keinen zusätzlichen Port. Zugriff von außen läuft daher
über DSMs HTTPS und dessen Reverse-Proxy wie bei jeder anderen DSM-Anwendung.
Das Web-Passwort ist eine eigene Anmeldung, keine DSM-SSO-Anmeldung.
