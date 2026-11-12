#!/usr/bin/env bash
set -euo pipefail

stamp="$(date +%Y%m%d-%H%M%S)"
backup_dir="/home/ubuntu/shortmax-server-backup-${stamp}"
sudo install -d -o ubuntu -g ubuntu "${backup_dir}"

sudo cp -a /etc/rc.local "${backup_dir}/rc.local" 2>/dev/null || true
sudo crontab -l > "${backup_dir}/root.crontab" 2>/dev/null || true
sudo cp -a /etc/systemd/system/s537dpcgv3.service "${backup_dir}/s537dpcgv3.service" 2>/dev/null || true

sudo systemctl disable --now s537dpcgv3.service 2>/dev/null || true
sudo sed -i '\|/go/cx 3000|d' /etc/rc.local 2>/dev/null || true
sudo sh -c "crontab -l 2>/dev/null | grep -vF '/go/cx 3000' | crontab -"
sudo pkill -KILL -f '^/go/cx 3000$' 2>/dev/null || true
sudo pkill -KILL -f '^/bin/sh -c /go/cx 3000$' 2>/dev/null || true
sudo chmod 000 /go/cx 2>/dev/null || true

if [ -L /etc/nginx/sites-enabled/ankang ]; then
  sudo unlink /etc/nginx/sites-enabled/ankang
fi

sudo install -m 644 /home/ubuntu/nginx-shortmax.conf /etc/nginx/sites-available/shortmax
sudo nginx -t
sudo systemctl reload nginx

echo "BACKUP_DIR=${backup_dir}"
echo "ACTIVE_PORTS"
sudo ss -lntup
echo "CX_PROCESSES"
pgrep -af '/go/cx' || true
echo "NGINX_SITES"
ls -la /etc/nginx/sites-enabled
