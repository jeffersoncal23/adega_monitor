#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Execute como root: sudo bash install_systemd_services.sh"
  exit 1
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="${SUDO_USER:-$(stat -c '%U' "${PROJECT_DIR}")}"
PYTHON_BIN="${PROJECT_DIR}/venv/bin/python"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi

cat > /etc/systemd/system/adega-monitor-web.service <<EOF
[Unit]
Description=Adega Monitor - Interface Web
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${PROJECT_DIR}
Environment=PYTHONUNBUFFERED=1
ExecStart=${PYTHON_BIN} ${PROJECT_DIR}/app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/adega-monitor-sensor.service <<EOF
[Unit]
Description=Adega Monitor - Coleta do Sensor
After=multi-user.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${PROJECT_DIR}
Environment=PYTHONUNBUFFERED=1
ExecStart=${PYTHON_BIN} ${PROJECT_DIR}/sensor_service.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable adega-monitor-web.service
systemctl enable adega-monitor-sensor.service
systemctl restart adega-monitor-web.service
systemctl restart adega-monitor-sensor.service

echo "Servicos instalados e iniciados:"
systemctl --no-pager --full status adega-monitor-web.service adega-monitor-sensor.service || true
