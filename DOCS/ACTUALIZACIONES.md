# ACTUALIZACIONES · sistema de update del servicio de licencias

Motor de actualización del software de NAIRA STUDIO, **integrado con las
licencias** (`Entitlement`). Un único backend (`license.naira-studio.com`) y
**dos modos de consumo** en la app:

- **In-app** — descarga, verifica e instala sin intervención (auto-update).
- **Aviso** — banner/diálogo "Actualización disponible" con enlace de descarga.

Complementa a [`ARQUITECTURA.md`](./ARQUITECTURA.md) §7. Contrato pensado para
los SDK de `SDK/electron` (JS) y `SDK/python` (PyQt6).

---

## 1. Principios

1. **Un backend, dos modos.** El mismo endpoint alimenta auto-update y aviso.
2. **Consciente de la licencia.** Si el entitlement cubre updates (`upd_until`),
   el cliente puede actualizar; si no, solo recibe avisos / parches de seguridad.
3. **Verificable.** Cada artefacto lleva `sha256`; el instalador se verifica antes
   de ejecutar.
4. **Nunca rompe la app.** Si no hay red o el endpoint falla, la app **sigue
   funcionando** (degrada al último estado conocido).
5. **Canales.** `stable` (por defecto) y `beta` (opt-in del usuario).

---

## 2. Contrato HTTP

### 2.1 Consulta de última versión

```
GET /api/v1/releases/latest
    ?product=<slug>&channel=stable&platform=win&arch=x64&current=1.2.0
```

Respuesta `200`:

```json
{
  "product": "suyoka-pdf-toolkit",
  "channel": "stable",
  "current": "1.2.0",
  "update_available": true,
  "update_required": false,
  "entitled": true,
  "latest": {
    "version": "1.3.0",
    "released_at": "2026-12-01T10:00:00Z",
    "mandatory": false,
    "min_supported_version": "1.1.0",
    "changelog_md": "### 1.3.0\n- Arreglado el merge de PDF con capas.",
    "artifacts": [
      {
        "platform": "win",
        "arch": "x64",
        "kind": "nsis",
        "url": "https://license.naira-studio.com/dl/suyoka-pdf-toolkit/1.3.0/SuyokaPdfToolkit-Setup-1.3.0.exe",
        "sha256": "9f2c…",
        "size_bytes": 84213760
      }
    ]
  }
}
```

Si no hay versión nueva: `update_available=false` y `latest` = última release
conocida (o `null`). Códigos: `400` parámetros inválidos · `404` producto/canal
desconocido · `429` rate limit.

Campos que decide el cliente:

| Campo | Significado |
|---|---|
| `update_available` | `latest.version > current` (semver). |
| `update_required` | `current < min_supported_version` → **bloquear** hasta actualizar. |
| `latest.mandatory` | Actualización de seguridad → **bloquear** hasta actualizar. |
| `entitled` | El entitlement del cliente cubre updates (`upd_until` vigente o `null`). |
| `latest.yanked` | La versión se retiró → no ofrecer (server ya la filtra). |

### 2.2 Feed para auto-update (opcional)

```
GET /api/v1/releases/<product>/<channel>.json
```

Devuelve el **feed estilo `electron-updater`** (generic provider) para el modo
in-app en Electron. En PyQt6 el cliente usa solo `/releases/latest`.

---

## 3. Reglas de versión

- **Semver** `MAJOR.MINOR.PATCH` (comparación estricta; pre-release `-beta.N`
  solo en canal beta).
- **Canales:** `stable` / `beta`. Cambiar de canal es decisión del usuario.
- **`mandatory`:** seguridad → la app no arranca su función principal hasta
  actualizar (el servidor además puede rechazar `/validate` con
  `update_required`).
- **`min_supported_version`:** por debajo, la app queda **obsoleta**; se le pide
  actualizar y las llamadas sensibles se rechazan.
- **`yanked`:** la versión se deja de ofrecer (el servidor no la devuelve).

---

## 4. Interacción con licencias

El token de licencia (§5 de `ARQUITECTURA.md`) incluye `upd_until`:

- `upd_until` futuro o `null` (de por vida, p. ej. tier *Lifetime*) → `entitled=true`.
- `upd_until` pasado (suscripción de updates caducada) → `entitled=false`:
  - La app **sigue funcionando** con su versión actual.
  - En modo aviso: se informa de la nueva versión, pero requiere renovar.
  - **Excepción:** si `mandatory=true` (seguridad), se permite actualizar igual.

> El servidor calcula `entitled` a partir del `Entitlement`; el cliente no lo
> decide.

---

## 5. Seguridad

- Todo por **HTTPS**.
- **`sha256` por artefacto**; el cliente verifica antes de instalar/ejecutar.
- (Opcional) **firma Ed25519 del manifiesto** con la misma clave pública del
  servicio: campo `latest.signature` + `key_id`. Permite validar el manifiesto
  incluso si un CDN se viera comprometido.
- **Rate limit** por IP/producto.
- El aviso nunca abre URLs no firmadas por el servicio.

---

## 6. UX (estados y textos)

| Estado | Cuándo | Acción del cliente |
|---|---|---|
| `up-to-date` | sin novedad | silencio (no molestar). |
| `available` | hay versión nueva, `entitled` | aviso con "Descargar" + "Más tarde". |
| `available-locked` | hay versión nueva, `!entitled` | aviso "renueva para actualizar". |
| `required` | `update_required` o `mandatory` | diálogo **modal** bloqueante + "Actualizar ahora". |
| `error` | sin red / fallo endpoint | log local, reintentar en el siguiente arranque. |

Textos ES/EN incluidos en los SDK (i18n del ecosistema: `de,en,es,fr,hi,it,ja,pt`).

---

## 7. Flujo por plataforma

- **Electron (Windows/mac/Linux):** `electron-updater` (generic provider) →
  descarga + `sha256` + instala + reinicia. Fallback a aviso si `electron-updater`
  no está disponible o el modo es `notify`.
- **PyQt6 (Windows primero):** `UpdateChecker` descarga el instalador a
  `AppData`, verifica `sha256`, lanza el wizard (`Setup.exe`) o el portable.
  Fallback: aviso con enlace.
- **Portable / sin instalador:** siempre modo aviso (descarga manual).

---

## 8. Uso desde el SDK

**Electron** (`SDK/electron/update-manager.js`):

```js
const { UpdateManager } = require('./update-manager');

const updater = new UpdateManager({
  product: 'suyoka-pdf-toolkit',
  currentVersion: app.getVersion(),
  mode: 'inapp',            // 'inapp' | 'notify'
  serviceUrl: 'https://license.naira-studio.com',
  getLicenseToken: () => license.getToken(),   // del SDK de licencias
});
await updater.check();      // decide y actúa según el estado
```

**PyQt6** (`SDK/python/naira_license/updater.py`):

```python
from naira_license.updater import UpdateChecker

checker = UpdateChecker(
    product="naira-quicktube",
    current_version="0.2.0",
    mode="notify",              # "inapp" | "notify"
    service_url="https://license.naira-studio.com",
    get_license_token=lambda: license.get_token(),
)
checker.updateAvailable.connect(lambda rel: ...)   # muestra diálogo/banner
checker.check()                 # no bloqueante (QThread)
```

---

## 9. Datos en servidor

Modelo `Release` (§4 de `ARQUITECTURA.md`, app `releases`): `product`, `version`,
`channel`, `platform`, `arch`, `download_url`, `sha256`, `size_bytes`,
`changelog_md`, `mandatory`, `min_supported_version`, `released_at`, `yanked`.
La lógica `entitled` se resuelve contra `Entitlement.updates_until`.

---

## 10. Pruebas y mock

`SDK/mock/releases-latest.example.json` reproduce una respuesta real para
desarrollar las apps **sin** backend. Checklist de pruebas:

- [ ] `current` = última → `up-to-date` (silencio).
- [ ] `current` < última y `entitled` → aviso "Descargar".
- [ ] `current` < última y `!entitled` → aviso "renueva".
- [ ] `mandatory=true` → modal bloqueante.
- [ ] `min_supported_version` > `current` → `required`.
- [ ] Sin red → la app abre igual (estado `error`, sin bloquear).
- [ ] `sha256` incorrecto en descarga → abortar y avisar.
