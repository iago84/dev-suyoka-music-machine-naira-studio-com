# suyoka-music-machine.naira-studio.com

Modulo **SaaS ERP** del ecosistema NAIRA STUDIO. Parte del sistema de recompensas
del crowdfunding Naira Studio. Proporciona gestion empresarial (facturacion,
inventario, clientes, proveedores, contabilidad) como acceso web incluido en
los tiers **premium** de la campaÃ±a.

Integra con el servidor de licencias `license.naira-studio.com` para validar
entitlements de clientes y backers.

## Stack

Django 6.x + Django REST Framework. SQLite en dev, PostgreSQL en prod.
Deploy **Linode 0-Docker** (venv + gunicorn + systemd + nginx).

| Elemento | Valor |
|---|---|
| Dominio | `suyoka-music-machine.naira-studio.com` |
| Puerto dev | `8053` |
| Puerto prod | `8054` (propuesto; verificar con `verificar_puertos.py`) |
| i18n | `de, en, es, fr, hi, it, ja, pt` |

## Puesta en marcha (local)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe manage.py migrate
.\start_8053.ps1 -Migrate
```

`start_8053.ps1` autolocaliza el `.venv`, carga `.env`, genera una `SECRET_KEY`
temporal y arranca en `http://127.0.0.1:8053`.

## API

El modulo ERP consume el servidor de licencias para verificar entitlements:
- `GET /api/v1/public-key` â€” clave publica del servidor de licencias
- `POST /api/v1/activate` â€” activar licencia de cliente
- `POST /api/v1/validate` â€” validar licencia y obtener entitlements

## Convenciones del ecosistema

- Gate anti-red en tests (`TESTING = "test" in sys.argv`)
- `SECURE_SSL_REDIRECT = False if TESTING else True` en todas las asignaciones
- `robots.txt` fuera de `i18n_patterns`
- `site_name` en context processors
- `APP_PORT` = puerto real de systemd/nginx
- Secretos solo en `.env` (nunca commiteados); solo `.env.example` versionado




