#!/usr/bin/env bash
# ==============================================================================
# setup-vps.sh — 1-Click VPS Provisioning Script for Discounts-TAN
# Supports Ubuntu 20.04 / 22.04 / 24.04 LTS and Debian 11 / 12
# ==============================================================================

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}======================================================${NC}"
echo -e "${BLUE}   Discounts-TAN VPS 1-Click Production Setup        ${NC}"
echo -e "${BLUE}======================================================${NC}"

if [[ $EUID -ne 0 ]]; then
   echo -e "${RED}[ERROR] This script must be run as root (use sudo).${NC}" 
   exit 1
fi

INSTALL_DIR="/opt/discounts-tan"
LOG_DIR="/var/log"

echo -e "\n${GREEN}[1/6] Updating system packages...${NC}"
apt-get update -y
apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-venv \
    curl \
    git \
    ca-certificates \
    tzdata

echo -e "\n${GREEN}[2/6] Configuring application directory at ${INSTALL_DIR}...${NC}"
mkdir -p "${INSTALL_DIR}"
mkdir -p "${INSTALL_DIR}/output"
mkdir -p "${INSTALL_DIR}/data/deals"
mkdir -p "${INSTALL_DIR}/logs"

# Copy repo files if running from within cloned repo
CURRENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${CURRENT_DIR}/python/cli.py" ]]; then
    echo "Copying files from ${CURRENT_DIR} to ${INSTALL_DIR}..."
    cp -ru "${CURRENT_DIR}/python" "${INSTALL_DIR}/"
    cp -ru "${CURRENT_DIR}/weeks" "${INSTALL_DIR}/"
    cp -ru "${CURRENT_DIR}/deploy" "${INSTALL_DIR}/"
    [[ -f "${CURRENT_DIR}/.env.example" ]] && cp -n "${CURRENT_DIR}/.env.example" "${INSTALL_DIR}/.env" || true
fi

echo -e "\n${GREEN}[3/6] Installing Python dependencies...${NC}"
python3 -m pip install --break-system-packages -r "${INSTALL_DIR}/python/requirements.txt" || \
python3 -m pip install -r "${INSTALL_DIR}/python/requirements.txt"

chmod +x "${INSTALL_DIR}/python/cli.py"

echo -e "\n${GREEN}[4/6] Installing systemd service and timer...${NC}"
cp "${INSTALL_DIR}/deploy/discounts-tan.service" /etc/systemd/system/
cp "${INSTALL_DIR}/deploy/discounts-tan.timer" /etc/systemd/system/

systemctl daemon-reload
systemctl enable discounts-tan.timer
systemctl restart discounts-tan.timer

echo -e "\n${GREEN}[5/6] Verifying timer schedule...${NC}"
systemctl status discounts-tan.timer --no-pager

echo -e "\n${GREEN}[6/6] Executing test dry-run run-weekly...${NC}"
cd "${INSTALL_DIR}"
python3 python/cli.py run-weekly --dry-run

echo -e "\n${BLUE}======================================================${NC}"
echo -e "${GREEN}🎉 VPS Provisioning Completed Successfully!${NC}"
echo -e "Weekly automation timer is active (runs every Sunday 6:00 AM)."
echo -e "Configuration: ${INSTALL_DIR}/.env"
echo -e "Logs: /var/log/discounts-tan-weekly.log"
echo -e "Manual trigger command: systemctl start discounts-tan.service"
echo -e "${BLUE}======================================================${NC}\n"
