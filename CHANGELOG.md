# Changelog · license.naira-studio.com

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y versionado `vMAJOR.MINOR.PATCH` (ver `DOCS/POLITICA_VERSIONADO.md` del ecosistema).

## [0.1.0] — 2026-12-03

### Añadido (F1 · scaffold)
- Proyecto Django con split de settings (`config/settings/{base,dev,prod}.py`),
  dispatcher por `DJANGO_ENV`, `utils.py` (dotenv + `parse_database_url`).
- Apps: `core`, `signing`, `catalog`, `accounts`, `licensing`, `orders`, `releases`.
- `robots.txt` fuera de i18n, `site_name` en context processors, gate SSL en tests.
- Artefactos de convención: `version.json`, `.env.example`, `.gitignore`, `README.md`,
  `deploy/linode/` (SETUP_ALL, systemd, nginx), `start_8057.ps1`.

### Añadido (F2 · licencias + API + Ed25519)
- Modelos: `Product`/`Edition`, `Customer`/`Backer`, `License`/`Entitlement`/
  `Activation`/`AuditEvent`, `Order`/`OrderLine`, `Release`/`ChannelSubscription`,
  `SigningKey`.
- Firma y verificación de tokens con **Ed25519** (`signing/services.py`).
- API DRF: `/public-key`, `/activate`, `/validate`, `/deactivate`, `/refresh`,
  `/products`, `/products/<slug>`, `/backers/redeem`, `/entitlements`.
- `management command` `import_backers` (idempotente, dry-run por defecto).

### Añadido (F4 · actualizaciones)
- `/releases/latest` y feed `/<product>/<channel>.json` (`electron-updater`).
- Lógica `entitled` contra `License.updates_until`; `mandatory` / `min_supported_version`.

### Añadido (F3 · SDKs)
- `SDK/electron/update-manager.js` (modos `inapp` / `notify`).
- `SDK/python/naira_license/updater.py` (`UpdateChecker`, diálogo PyQt6).
- `SDK/mock/releases-latest.example.json`.
