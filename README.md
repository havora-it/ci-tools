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
