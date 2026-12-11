#!/usr/bin/env bash
#
# SETUP_ALL.sh — Proyecto license.naira-studio.com (Linode, Ubuntu 22.04/24.04 LTS)
#
# Para ejecutar:
#   scp deploy/linode/SETUP_ALL.sh root@<IP>:/root/
#   ssh root@<IP> bash /root/SETUP_ALL.sh
#
# Es IDEMPOTENTE.
#
set -euo pipefail

# ========================================================================
# CONFIG
# ========================================================================
PROJECT_SLUG="license.naira-studio.com"
APP_DIR="LICENSE_NAIRA_STUDIO"
SERVICE_NAME="license"
REMOTE_APP_DIR="/opt/LICENSE_NAIRA_STUDIO"
DOMINIO="license.naira-studio.com"
PORT="8046"
WSGI_MODULE="config.wsgi:application"
ADMIN_EMAIL="admin@naira.studio"

SVC_UNIT="/etc/systemd/system/${SERVICE_NAME}.service"
NGINX_AVAIL="/etc/nginx/sites-available/${SERVICE_NAME}.conf"
NGINX_ENABLED="/etc/nginx/sites-enabled/${SERVICE_NAME}.conf"
ENV_FILE="/etc/${SERVICE_NAME}.env"
VENV_DIR="${REMOTE_APP_DIR}/venv"
LOG_DIR="/var/log/${SERVICE_NAME}"
RUNTIME_DIR="/run/${SERVICE_NAME}"
REQS_FILE="${REMOTE_APP_DIR}/requirements.txt"
ENV_EXAMPLE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.env.production.example"

ok()     { printf '\e[32m[ OK ]\e[0m  %s\n' "$*"; }
info()   { printf '\e[34m[INFO]\e[0m  %s\n' "$*"; }
warn()   { printf '\e[33m[WARN]\e[0m  %s\n' "$*" >&2; }
fail()   { printf '\e[31m[FAIL]\e[0m %s\n' "$*" >&2; exit 1; }
stage()  { printf '\n\e[1m==== %s ====\e[0m\n' "$*"; }
need()   { command -v "$1" >/dev/null 2>&1; }

stage "A) Privilegios"
if [[ $EUID -ne 0 ]]; then
  fail "Ejecuta este script con sudo o como root."
fi
ok "UID=$EUID root."

stage "B) Paquetes base (idempotente)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y >/dev/null 2>&1
PACKAGES=(
  python3 python3-pip python3-venv python3-dev
  nginx certbot python3-certbot-nginx
  curl ca-certificates gnupg lsb-release
  build-essential libssl-dev libffi-dev
  git
)
need nginx || apt-get install -y --no-install-recommends "${PACKAGES[@]}"
ok "Paquetes base presentes."

stage "C) Estructura de carpetas"
mkdir -p "${LOG_DIR}" "${RUNTIME_DIR}" /var/www/html
mkdir -p "${REMOTE_APP_DIR}"
chown -R www-data:www-data "${LOG_DIR}" "${REMOTE_APP_DIR}" || true
chmod 0755 "${REMOTE_APP_DIR}" "${LOG_DIR}" || true
ok "Carpetas: ${REMOTE_APP_DIR}  ${LOG_DIR}  ${RUNTIME_DIR}"

stage "D) Environment file ${ENV_FILE}"
ENV_WAS_CREATED=0
if [[ ! -f "${ENV_FILE}" ]]; then
  if [[ -f "${ENV_EXAMPLE}" ]]; then
    cp "${ENV_EXAMPLE}" "${ENV_FILE}"
    info "${ENV_FILE} creado desde plantilla — EDITAR."
  else
    cat > "${ENV_FILE}" <<'EOF'
DJANGO_ENV=prod
SECRET_KEY=__CAMBIAME__
ALLOWED_HOSTS=license.naira-studio.com
CSRF_TRUSTED_ORIGINS=https://license.naira-studio.com
DATABASE_URL=sqlite:////opt/LICENSE_NAIRA_STUDIO/db.sqlite3
EOF
    warn "${ENV_FILE} plantilla vacía creada."
  fi
  chown root:www-data "${ENV_FILE}"
  chmod 0640 "${ENV_FILE}"
  ENV_WAS_CREATED=1
else
  ok "${ENV_FILE} ya existe."
fi

stage "E) Entorno Python ${VENV_DIR}"
VENV_CREATED_HERE=0
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  info "Venv no encontrado — creando..."
  sudo -u www-data python3 -m venv "${VENV_DIR}"
  VENV_CREATED_HERE=1
fi
if [[ ${VENV_CREATED_HERE} -eq 1 ]]; then
  "${VENV_DIR}/bin/pip" install --upgrade --quiet pip setuptools wheel gunicorn
fi
if [[ -f "${REQS_FILE}" ]]; then
  if [[ ${VENV_CREATED_HERE} -eq 1 ]]; then
    info "Instalando requirements.txt..."
    sudo -u www-data "${VENV_DIR}/bin/pip" install -r "${REQS_FILE}"
    ok "requirements.txt instalado."
  else
    ok "Venv ya existe — no re-instalo requirements."
  fi
else
  warn "${REQS_FILE} no encontrado."
fi

stage "F) Unit file ${SVC_UNIT}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_UNIT="${SCRIPT_DIR}/${SERVICE_NAME}.service"
UNIT_CHANGED=0
if [[ -f "${SRC_UNIT}" ]]; then
  if [[ ! -f "${SVC_UNIT}" ]] || ! diff -q "${SRC_UNIT}" "${SVC_UNIT}" >/dev/null 2>&1; then
    cp "${SRC_UNIT}" "${SVC_UNIT}"
    chmod 0644 "${SVC_UNIT}"
    chown root:root "${SVC_UNIT}"
    systemctl daemon-reload
    info "Unit actualizada; daemon-reload."
    UNIT_CHANGED=1
  else
    ok "Unit idéntica."
  fi
else
  fail "Falta ${SRC_UNIT}."
fi

stage "G) Arrancar ${SERVICE_NAME}.service"
systemctl enable "${SERVICE_NAME}.service" >/dev/null
if [[ ${UNIT_CHANGED} -eq 1 ]] || ! systemctl is-active --quiet "${SERVICE_NAME}.service"; then
  systemctl restart "${SERVICE_NAME}.service" || warn "Primer arranque fallido — journalctl -u ${SERVICE_NAME}.service"
  sleep 2
fi
if systemctl is-active --quiet "${SERVICE_NAME}.service"; then
  ok "${SERVICE_NAME}.service activo."
else
  warn "${SERVICE_NAME}.service NO activo. Revisa SECRET_KEY en ${ENV_FILE}."
fi

stage "H) Nginx vhost ${NGINX_AVAIL}"
SRC_NGINX="${SCRIPT_DIR}/${SERVICE_NAME}.nginx.conf"
NGINX_CHANGED=0
if [[ -f "${SRC_NGINX}" ]]; then
  if [[ ! -f "${NGINX_AVAIL}" ]] || ! diff -q "${SRC_NGINX}" "${NGINX_AVAIL}" >/dev/null 2>&1; then
    cp "${SRC_NGINX}" "${NGINX_AVAIL}"
    NGINX_CHANGED=1
    info "Nginx config actualizada."
  else
    ok "Nginx config idéntica."
  fi
else
  fail "Falta ${SRC_NGINX}."
fi
if [[ ! -L "${NGINX_ENABLED}" ]] && [[ ! -f "${NGINX_ENABLED}" ]]; then
  ln -sf "${NGINX_AVAIL}" "${NGINX_ENABLED}"
fi
nginx -t || fail "nginx -t falló."
if [[ ${NGINX_CHANGED} -eq 1 ]]; then
  systemctl reload nginx
  ok "nginx reloaded."
else
  ok "nginx sin cambios."
fi

stage "I) Smoke test 127.0.0.1:${PORT}"
HTTP_STATUS=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "http://127.0.0.1:${PORT}/health" || echo "000")
case "${HTTP_STATUS}" in
  200|301|302|401|403) ok "Backend responde HTTP ${HTTP_STATUS}" ;;
  *) warn "Backend HTTP ${HTTP_STATUS} — revisa /var/log/${SERVICE_NAME}/error.log" ;;
esac

stage "J) Resumen ${PROJECT_SLUG}"
echo "  - ServiceName      : ${SERVICE_NAME}"
echo "  - AppDir (remoto)  : ${REMOTE_APP_DIR}"
echo "  - Port (gunicorn)  : ${PORT}"
echo "  - systemd unit     : ${SVC_UNIT}    (cambiada=${UNIT_CHANGED})"
echo "  - nginx            : ${NGINX_AVAIL} (cambiada=${NGINX_CHANGED})"
echo "  - Env file         : ${ENV_FILE}   (creado=${ENV_WAS_CREATED})"
echo "  - Venv             : ${VENV_DIR}   (creado aquí=${VENV_CREATED_HERE})"
echo "  - Logs             : tail -f ${LOG_DIR}/error.log"
echo
echo "POST-SETUP PENDIENTES:"
echo "  1. Editar ${ENV_FILE} (SECRET_KEY, DATABASE_URL, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, SIGNING_*_KEY_B64)"
echo "  2. systemctl restart ${SERVICE_NAME}.service"
echo "  3. Subir código + migrate + collectstatic"
if [[ -n "${DOMINIO}" ]]; then
echo "  4. certbot --nginx -d ${DOMINIO} --redirect -m ${ADMIN_EMAIL}"
fi
echo
ok "SETUP ${PROJECT_SLUG} terminado."
