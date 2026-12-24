# ci-tools

Gemeinsame CI-Bausteine für bashclub-Projekte.

## Projekt einbinden
`.forgejo/workflows/package.yml` im Projekt:

```yaml
on:
  push: { branches: [main], tags: ['v*'] }
  pull_request:
jobs:
  package:
    uses: bashclub/ci-tools/.forgejo/workflows/package.yml@v1
    with:
      smoke-test: "meinbefehl --help"
    secrets: inherit
```

- Push auf `main` → Paket landet in **testing**
- Tag `vX.Y.Z` → Paket landet in **release**
- Pull Request → nur bauen und testen

Inputs: `smoke-test` (Pflicht), `test-prepare`, `test-targets`, `deb-dists`, `rpm-targets`, `nfpm-config`, `formats`, `upgrade-test`.

### Update-Test
Mit `upgrade-test: true` testet jedes deb-Target nach der Neuinstallation zusätzlich das Update: Paket entfernen, Vorversion aus den
Paketquellen installieren (die `test-prepare` einrichtet, z. B. den release-Kanal), dann das neue Paket darüber installieren und den
`smoke-test` erneut ausführen. Der Test schlägt fehl, wenn dpkg dabei nachfragt (z. B. zu Konfigurationsdateien) oder das Update scheitert.
Gibt es noch keine ältere Version in den Paketquellen, wird er übersprungen.

### Nur deb bauen
Für Projekte ohne RPM-Pakete `formats: deb` setzen und `test-targets` auf deb-Distributionen beschränken.
Ohne RPM-Dateien veröffentlicht `pulp-publish` auch nichts nach RPM.

```yaml
    with:
      smoke-test: "meinbefehl --help"
      formats: deb
      test-targets: '["debian-12","debian-13","ubuntu-24.04"]'
```
### Anderes deb-Repository
`pulp-publish` lädt deb-Pakete standardmäßig in `deb-<channel>` (`deb-testing`, `deb-release`). Mit `deb-repository` geht es in ein
anderes Pulp-Repository, z. B. für ein eigenes Produkt:

```yaml
      - uses: https://code.bashclub.org/bashclub/ci-tools/pulp-publish@v1
        with:
          channel: testing
          deb-repository: havora-testing
          deb-dists: trixie
          pulp-url: ${{ secrets.PULP_URL }}
          pulp-user: ${{ secrets.PULP_USER }}
          pulp-password: ${{ secrets.PULP_PASSWORD }}
          signing-service: ${{ secrets.PULP_SIGNING_SERVICE }}
```

Der CI-Nutzer braucht Schreibrechte auf dieses Repository; die Distribution muss an das Repository gebunden sein (nicht an eine Publikation).

## Handbuch für man.bashclub.org
`man` baut das Handbuch eines Projekts (`docs/handbuch`) als statische Seite mit MkDocs + Material (nur Debian-Pakete),
prüft es gegen die CSP von man.bashclub.org und liefert es auf Wunsch per rsync aus. Jedes Projekt bekommt einen eigenen
Ordner (`https://man.bashclub.org/<project>/`); die Übersicht auf der Startseite entsteht auf dem Server aus den
`project.json` der Projekte. Der erste Eintrag der Navigation jedes Handbuchs („← Alle Handbücher“) führt zurück zur
Übersicht (`build.py --overview-url`, Standard der Ordner über `site-url`).

```yaml
      - uses: https://code.bashclub.org/bashclub/ci-tools/man@v1
        with:
          project: zsync
          shares: bashclub-zsync            # nur Handbücher, die vorher in Outline lagen
          deploy: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' && vars.MAN_DEPLOY == 'true' }}
          deploy-host: ${{ secrets.DOCS_DEPLOY_HOST }}
          deploy-key: ${{ secrets.DOCS_DEPLOY_KEY }}
          deploy-known-hosts: ${{ secrets.DOCS_DEPLOY_KNOWN_HOSTS }}
```

Aufbau der Quelle: `_collection.md` (Startseite, ihr Titel ist der Name des Handbuchs), `NN-bereich/_index.md` und
`NN-bereich/NN-artikel.md`, jede Datei mit Kopf (`--- title: … ---`). Die Nummern geben nur die Reihenfolge, die Adressen
lassen sie weg (`01-konzept/02-architektur.md` → `/konzept/architektur/`). Links zwischen den Artikeln relativ auf die
`.md`-Datei; `:::info` / `:::warning` … `:::` werden Hinweiskästen; Bilder aus dem Handbuch-Ordner (auch als
Raw-Adresse des Repositorys) werden lokal ausgeliefert. Kaputte Links und Anker lassen den Bau scheitern
(`mkdocs build --strict`).

Ergebnis in `build/man/<project>`: die Seite, `project.json` (Titel, Kurztext, Repository, Stand) und `redirects.caddy`
(alte Adressen von docs.bashclub.org aus dem Kopffeld `outline:` und den `shares` → neue Seiten, 301).

Lokal ansehen: `python3 man/build.py --project zsync --out /tmp/man/zsync` im Repository des Projekts, dann
`python3 -m http.server -d /tmp/man` und `http://localhost:8000/zsync/`.

