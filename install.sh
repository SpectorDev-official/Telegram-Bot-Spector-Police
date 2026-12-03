#!/usr/bin/env bash
## ================================================================== ##
##              SPECTOR POLICE BOT - INSTALLER & UPDATER              ##
##              تیم اسپکتور : https://t.me/SpectorDev                 ##
## ================================================================== ##

set -euo pipefail

REPO_SLUG="SpectorDev-official/Telegram-Bot-Spector-Police"
REPO_URL="https://github.com/${REPO_SLUG}.git"
ARCHIVE_MAIN_URL="https://github.com/${REPO_SLUG}/archive/refs/heads/main.tar.gz"
SERVICE_NAME="spector-policebot"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "${SCRIPT_DIR}/bot.py" ]; then
    BOT_DIR="${SCRIPT_DIR}"
else
    BOT_DIR="$(pwd)/Telegram-Bot-Spector-Police"
fi

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
fi

TMP_DIR=""
cleanup() {
    if [ -n "${TMP_DIR}" ] && [ -d "${TMP_DIR}" ]; then
        rm -rf "${TMP_DIR}" || true
    fi
}
trap cleanup EXIT

require_packages() {
    if command -v apt-get >/dev/null 2>&1; then
        $SUDO apt-get update -qq
        $SUDO apt-get install -y -qq python3 python3-venv python3-pip git curl tar mariadb-server >/dev/null
    fi
}

setup_database() {
    local db_name="$1"
    local db_user="$2"
    local db_pass="$3"
    if command -v systemctl >/dev/null 2>&1; then
        $SUDO systemctl enable --now mariadb >/dev/null 2>&1 || $SUDO systemctl enable --now mysql >/dev/null 2>&1 || true
    fi
    if command -v mysql >/dev/null 2>&1; then
        $SUDO mysql -e "CREATE DATABASE IF NOT EXISTS \`${db_name}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        $SUDO mysql -e "CREATE USER IF NOT EXISTS '${db_user}'@'localhost' IDENTIFIED BY '${db_pass}';"
        $SUDO mysql -e "CREATE USER IF NOT EXISTS '${db_user}'@'127.0.0.1' IDENTIFIED BY '${db_pass}';"
        $SUDO mysql -e "GRANT ALL PRIVILEGES ON \`${db_name}\`.* TO '${db_user}'@'localhost';"
        $SUDO mysql -e "GRANT ALL PRIVILEGES ON \`${db_name}\`.* TO '${db_user}'@'127.0.0.1';"
        $SUDO mysql -e "FLUSH PRIVILEGES;"
    fi
}

setup_env() {
    local env_file="${BOT_DIR}/.env"
    if [ -f "${env_file}" ]; then
        echo "[INFO] فایل .env از قبل وجود دارد و حفظ شد."
        return
    fi
    read -r -p "BOT_TOKEN: " bot_token
    read -r -p "SUDO_IDS (مثال 123456,789012): " sudo_ids
    read -r -p "DB_NAME [spector_police_db]: " db_name
    db_name="${db_name:-spector_police_db}"
    read -r -p "DB_USER [spector_police]: " db_user
    db_user="${db_user:-spector_police}"
    read -r -s -p "DB_PASS: " db_pass
    echo ""

    cat > "${env_file}" <<EOF
BOT_TOKEN=${bot_token}
SUDO_IDS=${sudo_ids}
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=${db_name}
DB_USER=${db_user}
DB_PASS=${db_pass}
EOF
    chmod 600 "${env_file}"
    setup_database "${db_name}" "${db_user}" "${db_pass}"
}

setup_venv() {
    if [ ! -d "${BOT_DIR}/.venv" ]; then
        python3 -m venv "${BOT_DIR}/.venv"
    fi
    "${BOT_DIR}/.venv/bin/pip" install --upgrade pip -q
    "${BOT_DIR}/.venv/bin/pip" install -r "${BOT_DIR}/requirements.txt" -q
}

setup_service() {
    if ! command -v systemctl >/dev/null 2>&1; then
        return
    fi
    local run_user
    run_user="$(id -un)"
    $SUDO tee "${SERVICE_FILE}" >/dev/null <<EOF
[Unit]
Description=Spector Police Telegram Group Management Bot
After=network-online.target mariadb.service mysql.service
Wants=network-online.target

[Service]
Type=simple
User=${run_user}
WorkingDirectory=${BOT_DIR}
EnvironmentFile=${BOT_DIR}/.env
ExecStart=${BOT_DIR}/.venv/bin/python ${BOT_DIR}/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    $SUDO systemctl daemon-reload
    $SUDO systemctl enable --now "${SERVICE_NAME}"
}

do_install() {
    require_packages
    if [ ! -f "${BOT_DIR}/bot.py" ]; then
        git clone "${REPO_URL}" "${BOT_DIR}"
    fi
    cd "${BOT_DIR}"
    setup_env
    setup_venv
    setup_service
    echo "[OK] ربات Spector Police با موفقیت نصب و راه‌اندازی شد."
}

do_update() {
    local check_only="${1:-false}"
    local local_ver="unknown"
    if [ -f "${BOT_DIR}/VERSION" ]; then
        local_ver="$(tr -d '[:space:]' < "${BOT_DIR}/VERSION")"
    fi

    TMP_DIR="$(mktemp -d)"
    curl -fsSL "${ARCHIVE_MAIN_URL}" -o "${TMP_DIR}/main.tar.gz"
    tar -xzf "${TMP_DIR}/main.tar.gz" -C "${TMP_DIR}"
    local extracted_dir
    extracted_dir="$(find "${TMP_DIR}" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
    local remote_ver="unknown"
    if [ -f "${extracted_dir}/VERSION" ]; then
        remote_ver="$(tr -d '[:space:]' < "${extracted_dir}/VERSION")"
    fi

    echo "Local version : ${local_ver}"
    echo "Remote version: ${remote_ver}"
    if [ "${check_only}" = "true" ]; then
        return 0
    fi

    cp -a "${extracted_dir}/app" "${BOT_DIR}/"
    if [ -d "${extracted_dir}/tests" ]; then
        cp -a "${extracted_dir}/tests" "${BOT_DIR}/"
    fi
    cp -a "${extracted_dir}/bot.py" "${extracted_dir}/requirements.txt" "${extracted_dir}/VERSION" "${extracted_dir}/README.md" "${extracted_dir}/.env.example" "${extracted_dir}/.gitignore" "${extracted_dir}/install.sh" "${BOT_DIR}/"
    chmod +x "${BOT_DIR}/install.sh"
    setup_venv
    if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files | grep -q "^${SERVICE_NAME}.service"; then
        $SUDO systemctl restart "${SERVICE_NAME}"
    fi
    echo "[OK] بروزرسانی به نسخه ${remote_ver} با حفظ .env انجام شد."
}

case "${1:-install}" in
    install) do_install ;;
    update)
        if [ "${2:-}" = "--check" ]; then
            do_update "true"
        else
            do_update "false"
        fi
        ;;
    start|stop|restart|status)
        $SUDO systemctl "$1" "${SERVICE_NAME}" --no-pager
        ;;
    logs)
        $SUDO journalctl -u "${SERVICE_NAME}" -n 50 --no-pager
        ;;
    *)
        echo "Usage: $0 {install|update [--check]|start|stop|restart|status|logs}"
        exit 1
        ;;
esac
