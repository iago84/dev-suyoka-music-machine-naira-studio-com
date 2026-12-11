#!/usr/bin/env bash
# =============================================================================
#  backup.sh — Backup diario de BD + media de license.naira-studio.com
#  Renderizado desde ARTEFACTOS_TRAE/I4_backup_timer/backup.sh.template
#  (patron de hispahindi.com). 0-Docker, systemd timer.
# =============================================================================
#
#  INSTALACION (ver RECETAS/RECETA-06_backup_y_restauracion.md):
#    1) sudo install -d -m 0750 /opt/LICENSE_NAIRA_STUDIO/deploy/backup
#       sudo install -m 0750 -o root -g root backup.sh \
#            /opt/LICENSE_NAIRA_STUDIO/deploy/backup/backup.sh
#    2) sudo cp license-backup.service license-backup.timer /etc/systemd/system/
#       sudo systemctl daemon-reload
#       sudo systemctl enable --now license-backup.timer
#
#  NOTA: NUNCA se versionan backups ni claves; /var/backups/license NO esta
#  bajo git. Las credenciales se leen de /etc/license.env (0640).
# =============================================================================

set -euo pipefail

# ---------------------------------------------------------------------------
# PARAMETROS
# ---------------------------------------------------------------------------
SVC="license"
APP_ROOT="/opt/LICENSE_NAIRA_STUDIO"
ENV_FILE="/etc/${SVC}.env"                # variables de entorno (secreto, 0640)
BACKUP_DIR="/var/backups/${SVC}"          # raiz de backups (GFS)
DAILY_DIR="${BACKUP_DIR}/daily"
WEEKLY_DIR="${BACKUP_DIR}/weekly"
MONTHLY_DIR="${BACKUP_DIR}/monthly"
RETENTION_DAYS="${RETENTION_DAYS:-14}"    # dias de retencion diaria
RETAIN_WEEKS="${RETAIN_WEEKS:-8}"         # semanas retenidas
RETAIN_MONTHS="${RETAIN_MONTHS:-6}"       # meses retenidos
RCLONE_REMOTE="${RCLONE_REMOTE:-}"        # p.ej. b2:bucket/license ; vacio = sin subida

# ---- Rutas derivadas (no editar) ------------------------------------------
# En este proyecto el codigo (manage.py, config/) vive en la raiz del deploy,
# no en un subdirectorio 'app'.
APP_DIR="${APP_ROOT}"
MEDIA_DIR="${APP_ROOT}/media"             # subidas de usuario
DB_SQLITE="${APP_DIR}/db.sqlite3"         # BD SQLite si el proyecto la usa

TS="$(date -u +%Y%m%dT%H%M%SZ)"
DB_DUMP="${DAILY_DIR}/db_${TS}.sql"
MEDIA_TGZ="${DAILY_DIR}/media_${TS}.tar.gz"

# ---------------------------------------------------------------------------
# Helpers de log (con fecha UTC en cada linea)
# ---------------------------------------------------------------------------
log()  { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
fail() { printf '[%s] ERROR: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >&2; exit 1; }

# ---------------------------------------------------------------------------
# Entorno: carga /etc/license.env (SECRET_KEY, credenciales de BD...).
# ---------------------------------------------------------------------------
if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "${ENV_FILE}"
  set +a
else
  log "Aviso: ${ENV_FILE} no existe; solo se usa el entorno del proceso."
fi

mkdir -p "${DAILY_DIR}" "${WEEKLY_DIR}" "${MONTHLY_DIR}"

log "=== Backup de ${SVC} (retencion ${RETENTION_DAYS} dias) ==="
log "Destino: ${BACKUP_DIR}"

# ---------------------------------------------------------------------------
# 1) Volcado de la BD
# ---------------------------------------------------------------------------
if [[ -f "${DB_SQLITE}" ]]; then
  # --- SQLite ---
  # Se usa el comando .backup: copia transaccionalmente consistente incluso con
  # la app escribiendo. 'cp' puede copiar la BD a medias y corromperla.
  command -v sqlite3 >/dev/null 2>&1 || fail "sqlite3 no instalado (apt install sqlite3)."
  log "Volcando SQLite: ${DB_SQLITE} -> ${DB_DUMP}"
  sqlite3 "${DB_SQLITE}" ".backup '${DB_DUMP}'"
else
  # --- PostgreSQL ---
  # Requiere credenciales exportadas por ${ENV_FILE} (DATABASE_URL).
  command -v pg_dump >/dev/null 2>&1 || fail "pg_dump no instalado (apt install postgresql-client)."
  log "Volcando PostgreSQL -> ${DB_DUMP}"
  pg_dump --format=plain --no-owner --no-privileges --file="${DB_DUMP}"
fi

# ---------------------------------------------------------------------------
# 2) Empaquetado de media (tar.gz)
# ---------------------------------------------------------------------------
PRODUCED=("${DB_DUMP}")
if [[ -d "${MEDIA_DIR}" ]]; then
  log "Empaquetando media: ${MEDIA_DIR} -> ${MEDIA_TGZ}"
  tar -czf "${MEDIA_TGZ}" -C "${APP_ROOT}" media
  PRODUCED+=("${MEDIA_TGZ}")
else
  log "Aviso: no existe ${MEDIA_DIR}; se omite el tar de media."
fi

# ---------------------------------------------------------------------------
# 3) VERIFICACION OBLIGATORIA antes de rotar
#    No se borra NINGUN backup antiguo hasta confirmar que los nuevos existen
#    y tienen tamano > 0.
# ---------------------------------------------------------------------------
for f in "${PRODUCED[@]}"; do
  [[ -f "${f}" ]] || fail "Backup esperado no generado: ${f}"
  [[ -s "${f}" ]] || fail "Backup vacio (0 bytes): ${f}"
done
log "Verificado: los backups nuevos existen y tienen tamano > 0."

# 3b) Manifiesto con checksum SHA-256 de cada volcado (evidencia de integridad)
MANIFEST="${DAILY_DIR}/manifest_${TS}.json"
{
  printf '{"ts":"%s","svc":"%s","files":[' "${TS}" "${SVC}"
  primero=1
  for f in "${PRODUCED[@]}"; do
    [[ ${primero} -eq 0 ]] && printf ','
    primero=0
    printf '{"name":"%s","sha256":"%s","bytes":%s}' \
      "$(basename "${f}")" "$(sha256sum "${f}" | cut -d' ' -f1)" "$(stat -c%s "${f}")"
  done
  printf ']}\n'
} > "${MANIFEST}"
[[ -s "${MANIFEST}" ]] || fail "Manifiesto vacio: ${MANIFEST}"
log "Manifiesto de integridad: ${MANIFEST}"

# ---------------------------------------------------------------------------
# 4) Rotacion GFS: promocion semanal/mensual + purga por antiguedad.
# ---------------------------------------------------------------------------
log "Rotacion GFS: diario ${RETENTION_DAYS}d / semanal ${RETAIN_WEEKS}sem / mensual ${RETAIN_MONTHS}mes"

if [[ "$(date -u +%u)" == "1" ]]; then
  for f in "${PRODUCED[@]}" "${MANIFEST}"; do
    cp -a "${f}" "${WEEKLY_DIR}/"
  done
  log "Promocionada copia del dia a ${WEEKLY_DIR}"
fi

if [[ "$(date -u +%d)" == "01" ]]; then
  for f in "${PRODUCED[@]}" "${MANIFEST}"; do
    cp -a "${f}" "${MONTHLY_DIR}/"
  done
  log "Promocionada copia del dia a ${MONTHLY_DIR}"
fi

find "${DAILY_DIR}"   -type f \( -name 'db_*.sql' -o -name 'media_*.tar.gz' -o -name 'manifest_*.json' \) -mtime +"${RETENTION_DAYS}" -delete
find "${WEEKLY_DIR}"  -type f \( -name 'db_*.sql' -o -name 'media_*.tar.gz' -o -name 'manifest_*.json' \) -mtime +$(( RETAIN_WEEKS * 7 )) -delete
find "${MONTHLY_DIR}" -type f \( -name 'db_*.sql' -o -name 'media_*.tar.gz' -o -name 'manifest_*.json' \) -mtime +$(( RETAIN_MONTHS * 31 )) -delete

# 5) Copia externa (best-effort): si RCLONE_REMOTE esta definido, sube el dia.
if [[ -n "${RCLONE_REMOTE}" ]]; then
  if command -v rclone >/dev/null 2>&1; then
    log "Subiendo a ${RCLONE_REMOTE} (rclone)..."
    if rclone copy "${DAILY_DIR}" "${RCLONE_REMOTE}/daily" --include "db_${TS}*" --include "media_${TS}*" --include "manifest_${TS}*"; then
      log "Subida externa completada."
    else
      printf '[%s] AVISO: fallo la subida externa (se conserva el backup local)\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >&2
    fi
  else
    printf '[%s] AVISO: RCLONE_REMOTE definido pero rclone no instalado\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >&2
  fi
fi

log "Backups actuales en ${BACKUP_DIR}:"
ls -1sh "${DAILY_DIR}" || true
log "=== Backup de ${SVC} completado ==="
