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

Inputs: `smoke-test` (Pflicht), `test-prepare`, `test-targets`, `deb-dists`, `rpm-targets`, `nfpm-config`.