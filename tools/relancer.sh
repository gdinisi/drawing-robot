#!/bin/bash
# Relance main.py (et redémarre l'Arduino si $1 = mega : sa position actuelle devient l'origine).
# Journal dans ~/main.log, PID dans ~/main.pid.
[ -f ~/main.pid ] && kill "$(cat ~/main.pid)" 2>/dev/null
pkill -f "python3* .*main\.py" 2>/dev/null   # aussi un main.py lancé à la main (un seul à la fois)
sleep 0.5
cd "${DOSSIER_ROBOT:-$HOME/Desktop/robot/raspberry}"   # dossier raspberry/ de ce dépôt sur la Pi
nohup python3 -u main.py > ~/main.log 2>&1 &
echo $! > ~/main.pid
for i in $(seq 1 180); do grep -q "setup completed\|tourne déjà" ~/main.log && break; sleep 0.5; done   # jusqu'à 90 s (démarrage à froid lent)
if [ "$1" = "mega" ]; then
  python3 -c "import serial,time; s=serial.Serial(\"/dev/ttyACM0\",115200); time.sleep(0.2); s.close()"
  for i in $(seq 1 40); do grep -q "pret" ~/main.log && break; sleep 0.5; done
fi
cat ~/main.log
