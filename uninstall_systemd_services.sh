#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Execute como root: sudo bash uninstall_systemd_services.sh"
  exit 1
fi

systemctl disable --now adega-monitor-web.service || true
systemctl disable --now adega-monitor-sensor.service || true

rm -f /etc/systemd/system/adega-monitor-web.service
rm -f /etc/systemd/system/adega-monitor-sensor.service

systemctl daemon-reload

echo "Servicos removidos."
