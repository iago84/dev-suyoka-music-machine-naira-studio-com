#!/usr/bin/env bash
# =============================================================================
#  restore.sh — Restauracion desde un backup verificado (0-Docker)
#  Renderizado desde ARTEFACTOS_TRAE/I4_backup_timer/restore.sh.template
#
#  Uso: restore.sh <db|media> <fichero> <destino>
#    restore.sh db    /var/backups/license/daily/db_20261203T033000Z.sql /tmp/restore.sqlite3
#    restore.sh media /var/backups/license/daily/media_20261203T033000Z.tar.gz /tmp/restore_media
#  Verifica el checksum contra el manifest_*.json del mismo directorio antes de
#  restaurar (ver RECETAS/RECETA-06_backup_y_restauracion.md).
# =============================================================================
set -euo pipefail

SVC="license"

TIPO="${1:?falta <db|media>}"
ORIGEN="${2:?falta <fichero>}"
DESTINO="${3:?falta <destino>}"
log() { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

[[ -f "${ORIGEN}" ]] || { echo "no existe ${ORIGEN}" >&2; exit 1; }
[[ -s "${ORIGEN}" ]] || { echo "fichero vacio ${ORIGEN}" >&2; exit 1; }

# 1) Verificacion de integridad contra el manifest del mismo directorio.
DIR="$(dirname "${ORIGEN}")"
MANIFEST="$(ls -1 "${DIR}"/manifest_*.json 2>/dev/null | tail -n1 || true)"
if [[ -n "${MANIFEST}" ]]; then
  ESPERADO="$(python3 - "$MANIFEST" "$(basename "${ORIGEN}")" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]))
print(next((f["sha256"] for f in m["files"] if f["name"]==sys.argv[2]), ""))
PY
)"
  REAL="$(sha256sum "${ORIGEN}" | cut -d' ' -f1)"
  [[ -n "${ESPERADO}" && "${ESPERADO}" == "${REAL}" ]] || { echo "checksum no cuadra (${REAL} != ${ESPERADO})" >&2; exit 1; }
  log "Checksum verificado OK."
else
  log "Aviso: sin manifest en ${DIR}; se restaura sin verificar checksum."
fi

# 2) Restauracion.
case "${TIPO}" in
  db)
    if [[ "${ORIGEN}" == *.sql ]]; then
      # Volcado de texto: SQLite o Postgres en formato plano.
      if head -c1 "${ORIGEN}" | grep -q "SQLite"; then
        cp "${ORIGEN}" "${DESTINO}"; log "SQLite restaurado -> ${DESTINO}"
      else
        psql "${DESTINO}" -f "${ORIGEN}"; log "PostgreSQL restaurado en ${DESTINO}"
      fi
    else
      echo "tipo db no soportado: ${ORIGEN}" >&2; exit 1
    fi
    ;;
  media)
    mkdir -p "${DESTINO}"; tar -xzf "${ORIGEN}" -C "${DESTINO}"; log "Media restaurada -> ${DESTINO}"
    ;;
  *) echo "tipo desconocido: ${TIPO}" >&2; exit 1 ;;
esac

log "Restauracion completada: ${ORIGEN} -> ${DESTINO}"
