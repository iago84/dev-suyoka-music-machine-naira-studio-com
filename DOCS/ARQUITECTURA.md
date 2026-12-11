# ARQUITECTURA · `license.naira-studio.com`

Servicio de **licencias, entitlements y actualizaciones** para el software de
NAIRA STUDIO. Da cobertura a:

- **SUYOKA SOFTWARE** (apps de escritorio Electron/JS).
- **IDEAL APPS / Kura** y **NairaDL / QuickTube Downloader** (apps PyQt6/Python).
- **Compradores** (Stripe / venta directa) y **backers de Kickstarter**.
- **Web/API** (módulos SaaS) que necesiten comprobar derechos.

> **Estado:** F0 · Diseño y arquitectura (este documento). No hay código todavía.
> **Decisión de alcance (2026-12-03):** proyecto Django nuevo en `WITH DOMAIN`,
> carpeta = subdominio canónico; SDKs Electron (JS) + PyQt6 (Python) + diseño/mock.
> **Añadido posterior:** sistema de actualizaciones in-app o por aviso de
> "actualización disponible".

---

## 1. Por qué existe (problema actual)

Cada app de SUYOKA lleva su propio `html/license-manager.js`, que hoy es
**client-side e inseguro**:

- Genera y guarda claves en `localStorage` (`suyoka_licenses`) → el usuario puede
  editar el `localStorage` y "crear" licencias.
- `activate()` y `validate()` no consultan ningún servidor: cualquiera con la
  consola abierta se autoconcede perpetual.
- No hay revocación, ni límite de dispositivos, ni comprobación de integridad.
- `METODOLOGIA.md` §7 ya lista como pendiente "Implementar servidor de licencias
  centralizado".

Este proyecto **es** ese servidor, y además centraliza compradores y backers bajo
un único sistema de **entitlements** + un canal de **actualizaciones**.

---

## 2. Principios de diseño

1. **La clave privada nunca sale del servidor.** El cliente solo lleva la
   **clave pública Ed25519** embebida en el SDK.
2. **Funciona sin red.** Activación online una vez → *token firmado* que la app
   valida **offline**. La red solo se usa para refrescar / revocar / actualizar.
3. **Un solo concepto manda: el `Entitlement`.** La app no pregunta "¿es válida mi
   clave?", pregunta "¿qué puedo hacer?" (producto + features + updates hasta).
4. **Todo es auditable.** Cada activación, validación, descarga y canje de backer
   queda registrado.
5. **Convenciones del ecosistema.** Dry-run, idempotencia, gate anti-red en tests,
   `SECURE_SSL_REDIRECT = False if TESTING`, `robots.txt` fuera de `i18n_patterns`,
   `site_name` en context processors, `APP_PORT` = puerto real, i18n 8 idiomas,
   gate de deploy C01–C16, versionado `vMAJOR.MINOR.PATCH`.

---

## 3. Ubicación, stack y puertos

| Elemento | Valor |
|---|---|
| Carpeta | `TO WORK ON QUICK/WITH DOMAIN/license.naira-studio.com/` |
| Dominio | `license.naira-studio.com` |
| Stack | Django 5.x + Django REST Framework + PyNaCl (Ed25519) |
| BD | SQLite en dev · PostgreSQL en prod |
| Deploy | Linode **0-Docker** (venv + gunicorn + systemd + nginx), `SETUP_ALL.sh` |
| Puerto dev (propuesto) | `8057` *(verificar con `verificar_puertos.py`)* |
| Puerto prod (propuesto) | `8046` *(verificar; rango prod libre 8037–8049 / 8056–8099)* |
| i18n | `de, en, es, fr, hi, it, ja, pt` |
| Referencias de estructura | `naira-studio.com` (config/settings split, `core/`, `locale/`, `deploy/linode/`) |

> Los puertos son una **propuesta**; se fijan y se comprueban en el scaffold (F1),
> no antes.

---

## 4. Modelo de dominio

Apps Django dentro del proyecto (nombres de trabajo):

### `catalog` — productos y ediciones
- **`Product`**: la app. `slug`, `name`, `platform` (`electron` | `pyqt6` | `web`
  | `api`), `category`, `is_active`.
- **`Edition`**: plan de venta del producto. `code` (`free`, `trial`,
  `perpetual`, `subscription_monthly`, `subscription_yearly`, `backer_bundle`),
  `name`, `features` (JSON), `updates_months` (0 = solo bugfixes / `null` = de por
  vida), `price_eur`, `product`.

### `accounts` — clientes y backers
- **`Customer`**: comprador. `email` (único), `name`, `country`, `locale`,
  `stripe_customer_id`, `user` (opcional).
- **`Backer`**: backer de Kickstarter. `backer_number`, `email`, `name`,
  `pledge_tier` (ver §8), `pledge_amount_eur`, `kickstarter_id`, `redeemed_at`,
  FK → `Customer` (se crea/vincula al canjear).

### `licensing` — licencias y activaciones
- **`License`**: `key` (legible `XXXX-XXXX-XXXX-XXXX`, único), `product`,
  `edition`, `customer`, `origin` (`stripe` | `kickstarter` | `manual`),
  `status` (`active` | `revoked` | `expired` | `suspended`),
  `max_activations`, `updates_until` (fecha o `null` = de por vida), `issued_at`,
  `notes`.
- **`Entitlement`**: la respuesta que consume la app. `customer`, `product`,
  `features` (JSON), `updates_until`, `source_license`, `created_at`. Único por
  `(customer, product)`.
- **`Activation`** / dispositivo: `license`, `machine_id` (hash), `platform`,
  `os`, `app_version`, `first_seen`, `last_seen`, `last_ip_hash`,
  `revoked`.
- **`AuditEvent`**: `kind` (`activate` | `validate` | `deactivate` | `revoke` |
  `redeem` | `update_check`), `license`, `activation`, `at`, `meta` (JSON).

### `orders` — pedidos y pledges
- **`Order`**: `customer`, `origin`, `external_id` (Stripe session / KS pledge id),
  `amount_eur`, `status`, `created_at`, líneas → licencias generadas.

### `releases` — actualizaciones
- **`Release`**: `product`, `version` (semver), `channel` (`stable` | `beta`),
  `platform` (`win` | `mac` | `linux` | `any`), `arch`, `download_url`,
  `sha256`, `size_bytes`, `changelog_md`, `mandatory` (bool),
  `min_supported_version`, `released_at`, `yanked` (bool).
- **`ChannelSubscription`** *(opcional)*: `customer`, `product`, `channel`.

### `signing` — claves
- **`SigningKey`**: `key_id`, `public_key`, `private_key` (**cifrada**, solo
  servidor), `algorithm` (`ed25519`), `created_at`, `active`, `rotated_at`.

---

## 5. Firma Ed25519 y validación híbrida

### 5.1 Claves
- Un par Ed25519 por **entorno** (dev/prod) y por **`key_id`** (para rotación).
- La **clave pública** viaja embebida en cada SDK (`public_key` + `key_id`).
- La **clave privada** cifrada en BD/`.env`; solo el servidor firma.

### 5.2 Token de licencia (offline)
Al activar/refrescar, el servidor devuelve un **token firmado** (JWT compacto o
binario; firma Ed25519, `key_id` en cabecera). Payload:

```json
{
  "lic": "LIC-8F2A-...",
  "prd": "suyoka-pdf-toolkit",
  "edn": "perpetual",
  "sub": "<hash cliente>",
  "feat": ["export", "batch", "ocr"],
  "upd_until": "2027-12-03",
  "min_ver": "1.2.0",
  "max_act": 3,
  "mid": "<hash machine_id>",
  "iat": 1764800000,
  "exp": 1796336000,
  "nonce": "…"
}
```

- La app guarda el token (Electron: `app.getPath('userData')`; PyQt6:
  `QStandardPaths.AppDataLocation`) **cifrado con la clave del SO** cuando sea
  posible — nunca `localStorage` en claro.
- **Validación offline:** verificar firma con la pública + comprobar `exp` /
  `upd_until` / `mid`. Sin red, la app funciona dentro de la **ventana de gracia**
  (p. ej. 30 días desde `iat`) aunque no possa refrescar.

### 5.3 Validación online (refresco y revocación)
- Al arrancar, si hay red, la app llama a `/validate`. El servidor puede:
  devolver token nuevo, marcar `valid=false` (revocada) o `update_required`.
- **Revocación:** lista firmada de licencias revocadas ("CRL") o respuesta directa
  en `/validate`. Sin red, aplica la política de gracia.
- **Anti-replay:** cada petición firmada con **HMAC del cuerpo** usando un
  `app_secret` por producto + `timestamp` + `nonce`; el servidor rechaza
  repeticiones y desfases > N minutos.

---

## 6. API REST (`/api/v1/`)

| Método | Endpoint | Para qué |
|---|---|---|
| `GET` | `/public-key` | Clave pública + `key_id` (por si el SDK no la lleva embebida). |
| `POST` | `/activate` | `{license_key, product, machine_id, app_version}` → `{token, entitlements}`. |
| `POST` | `/validate` | `{token\|license_key, machine_id, app_version}` → `{valid, reason, entitlements, update}`. |
| `POST` | `/deactivate` | Libera un dispositivo de la licencia. |
| `POST` | `/refresh` | Renueva el token (suscripción / updates). |
| `GET` | `/products` · `/products/<slug>` | Catálogo público de apps/ediciones. |
| `GET` | `/releases/latest` | `?product=&channel=&platform=&current=` → última release + `mandatory`/`min_supported`. |
| `GET` | `/releases/<product>/<channel>.json` | Feed estilo `electron-updater` (generic provider). |
| `POST` | `/backers/redeem` | `{code\|email, pledge_tier}` → genera `Customer` + entitlements. |
| `GET` | `/entitlements` | Derechos del cliente autenticado. |
| `GET` | `/health` | Sonda para systemd/nginx. |

- **Respuesta de error uniforme:** `{ "error": {"code": "...", "message": "..."} }`.
- **Rate limiting** por IP y por `license_key`.
- Versionado de API en la ruta (`/v1/`); el token lleva `key_id` para rotar sin
  romper clientes.

---

## 7. Sistema de actualizaciones (in-app + aviso)

**Un solo backend, dos modos de consumo.** El endpoint `/releases/latest` (y el
feed `/<product>/<channel>.json`) alimenta ambos.

### 7.1 Modo in-app (auto-instalación)
- **Electron:** `electron-updater` con **generic provider** apuntando al feed del
  servicio; descarga, verifica `sha256`, instala y reinicia. Firma opcional del
  instalador (código).
- **PyQt6:** `UpdateChecker` propio → compara semver, descarga el instalador a
  `AppData`, verifica `sha256` y lanza el wizard/`start.exe` o abre el instalador.

### 7.2 Modo aviso ("actualización disponible")
- Si no se auto-instala, la app muestra **banner/diálogo**: versión nueva,
  `changelog_md`, botón **Descargar** (abre URL firmada) y **Recordar luego**.
- Aplica a apps sin auto-updater o a plataformas sin paquete.

### 7.3 Reglas de comparación y política
- Comparación **semver**; canales `stable` / `beta` (opt-in).
- `mandatory = true` (p. ej. fallo de seguridad) → la app **bloquea** hasta
  actualizar.
- `min_supported_version` → por debajo, el servidor responde `update_required` y
  las APIs sensibles se rechazan.
- `yanked = true` → se deja de ofrecer esa versión.
- **Updates ligados a entitlement:** `upd_until` en el token. Si la cobertura de
  updates caducó, la app sigue funcionando pero **no recibe updates nuevos**
  (o solo bugfixes, según edición). Backers *Lifetime* → `upd_until = null`.

> **Detalle completo, contrato HTTP y módulos cliente:**
> [`DOCS/ACTUALIZACIONES.md`](./ACTUALIZACIONES.md),
> `SDK/electron/update-manager.js` y `SDK/python/naira_license/updater.py`.

---

## 8. Compradores y backers de Kickstarter

### 8.1 Mapeo tier → entitlements
| Tier Kickstarter | Precio | Productos / derechos |
|---|---|---|
| Early Bird | 5 € | Pack wallpapers + créditos (sin licencia de app). |
| Starter | 15 € | 1 app a elegir (licencia). |
| Creative Bundle | 29 € | 3 apps (Art Code Lab + Autodesigner + 1). |
| Pro | 49 € | QuickTube Pro + 1 módulo SaaS (1 año). |
| Full Suite | 99 € | Todas las apps + 1 módulo SaaS anual. |
| Studio Pro | 199 € | Todas + 3 módulos SaaS + soporte (límite 100). |
| Lifetime Studio | 499 € | Todas + **updates de por vida** + módulos SaaS de por vida (límite 50). |
| Partner / Investor | 1.000 €+ | Todo + sesión 1:1 + módulo a medida (límite 20; **sin equity**). |

> Los precios y descripciones vienen de `CROWDFUNDING-NAIRA-STUDIO/12-RECOMPENSAS-KICKSTARTER.md`;
> este servicio solo traduce cada tier a `Product`/`Edition`/`Entitlement`.

### 8.2 Canje e importación
- **`management command` `import_backers <csv>`** (idempotente, dry-run por
  defecto): columnas `email, name, backer_number, pledge_tier, pledge_amount`.
  Crea/actualiza `Backer` y, al canjear, `Customer` + `License` + `Entitlement`.
- **`/backers/redeem`**: el backer introduce su **email o código** y recibe sus
  claves / token. Envía email de bienvenida con las license keys.
- **Venta directa (Stripe):** webhook → `Order` → licencias + entitlements.

### 8.3 Bundle "Suyoka Tools"
- Las apps de SUYOKA entran como **recompensa/bundle propio** "Suyoka Tools"
  (tier intermedio o add-on). Requiere **medir antes** su madurez (ver §10) y
  resolver la **discrepancia 10 vs 28 apps** del `STATUS.md`.

---

## 9. SDKs cliente

### 9.1 Electron (JS) — apps SUYOKA
- Paquete `suyoka-license` que **reemplaza** `html/license-manager.js`.
- Verificación de firma **en el proceso main** (no en el renderer); el renderer
  solo ve estado (`valid`, `features`, `updates`).
- API: `Suyoka.activate(key)`, `Suyoka.status()`, `Suyoka.checkUpdates()`,
  `Suyoka.onUpdateAvailable(cb)`.
- Se integra como base del **"Suyoka Engine"** (app #1 del `STATUS.md`: licensing,
  updates, settings, dark mode, i18n compartidos).

### 9.2 Python / PyQt6 — IDEAL APPS/Kura y NairaDL/QuickTube
- Paquete `naira_license` (`pip install`), verificación Ed25519 con `PyNaCl`.
- `LicenseClient(product, public_key)`: `.activate(key)`, `.validate()`,
  `.check_updates()`, `.entitlements()`.
- Incluye **diálogo de activación** y **banner de actualización** reutilizables en
  Qt.

### 9.3 Diseño + mock (sin backend)
- Carpeta `SDK/mock/`: contrato **OpenAPI** + ejemplos JSON de todas las
  respuestas + **servidor mock** (respuestas fijas) para desarrollar apps sin
  desplegar el servicio.

---

## 10. Integración con SUYOKA SOFTWARE (apps extra)

- El `STATUS.md` lista **28 apps "Scaffolded"** (Engine, Media, Files, PDF,
  Privacy, AI, Dev, Creators), pero `02_APPS/` solo tiene **11 carpetas reales**
  (audiobook-generator, disk-analyzer, duplicate-hunter, file-renamer,
  media-converter, metadata-cleaner, ocr-studio, pdf-toolkit, stem-extractor,
  subtitle-studio, youtube-downloader).
- **Tarea previa obligatoria:** medir cada app (10 bloques, estilo
  `08-STATUS-APPS-FOR-REWARD.md`) y **resolver la discrepancia 10/11 vs 28**
  antes de prometer el bundle.
- Cada app integrada:
  1. Sustituye `license-manager.js` por el SDK Electron.
  2. Declara su `Product` + `Edition(s)` en el servicio.
  3. Conecta `electron-updater` (o el aviso) al endpoint de releases.
  4. Añade "actualización disponible" en la UI.

---

## 11. Seguridad y RGPD

- Clave privada **cifrada**, solo servidor; nunca en cliente ni en logs.
- HTTPS obligatorio; **HMAC + timestamp + nonce** en endpoints sensibles.
- `machine_id` = hash de identificadores de hardware (no datos crudos).
- Rate limiting; bloqueo por fuerza bruta de claves.
- **Rotación de claves** vía `key_id`.
- **RGPD:** datos de compradores/backers (email, país, importe) → base legal,
  **retención definida**, derecho de acceso/borrado; páginas legales del
  ecosistema; `AuditEvent` sin PII innecesaria.
- Secretos solo en `.env` (nunca commiteados).

---

## 12. No funcionales y convenciones

- **i18n:** 8 idiomas; gate **anti-red** obligatorio en tests
  (`if kwargs.get("raw"): return` + `TESTING`/`RUNNING_TESTS`).
- **Tests:** `SECURE_SSL_REDIRECT = False if TESTING else …` **en todas** las
  asignaciones; `robots.txt` fuera de `i18n_patterns`; `site_name` en context
  processors.
- **Escritores idempotentes y dry-run por defecto.**
- **Versionado** `vMAJOR.MINOR.PATCH` + `CHANGELOG.md` (dos fuentes).
- **Deploy gate** `Z4_deploy_gate.py` (C01–C16) en verde antes de producción.
- **Registro único:** reservar el lote en `REGISTRO_SESIONES_Y_TAREAS.md`
  (§3/§5/§8 + reservas §7) antes y después.

---

## 13. Fases (roadmap)

| Fase | Entregable |
|---|---|
| **F0** | Este documento de arquitectura. ✅ |
| **F1** | Scaffold Django en `WITH DOMAIN/license.naira-studio.com` (convenciones + gates + puerto verificado). |
| **F2** | Modelos + admin + API + firma Ed25519 + import de backers. |
| **F3** | SDK Electron (JS) + SDK PyQt6 (Python) + `mock/` (OpenAPI). |
| **F4** | Sistema de actualizaciones (feed + in-app + aviso). |
| **F5** | Medir/integrar apps SUYOKA + bundle "Suyoka Tools" + tests/smoke/auditoría + deploy. |

---

## 14. Decisiones abiertas (a confirmar antes de F1/F2)

- [ ] Puertos definitivos (`8057`/`8046` propuestos) tras `verificar_puertos.py`.
- [ ] ¿El servicio ES el hub del ecosistema, o se **enlaza** desde
  `naira-studio.com`? (hoy se asume proyecto propio con su propio dominio).
- [ ] Formato del token: **JWT compacto** (fácil) vs **binario CBOR** (más pequeño)
  — propuesto JWT para arrancar.
- [ ] ¿El pool "8 tools PyQt6" de `naira-studio.com` entra como `Product` en el
  catálogo desde ya? (recomendado: sí, aunque sea en `is_active=false`).
- [ ] Método de licencia para el bundle "Suyoka Tools": ¿una **clave de bundle**
  o **una clave por app** ligadas al mismo cliente?
