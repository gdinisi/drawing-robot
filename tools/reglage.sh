#!/bin/bash
# Réglage du stylo depuis le SSH : la position actuelle du stylo devient sa position haute, le chariot va au centre
# du cercle, le stylo descend en position d'écriture et y reste [secondes] (10 par défaut, 80 au plus) pour être
# ajusté à la main dans son support, puis il remonte et le chariot revient à l'origine. Sans bouton.
# Usage sur la Pi : ~/reglage.sh [secondes]
duree=${1:-10}
if ! { [ -f ~/main.pid ] && kill -0 "$(cat ~/main.pid)" 2>/dev/null; }; then
  echo "main.py ne tournait pas : lancement (jusqu'à 90 s après un démarrage à froid)..."
  ~/relancer.sh > /dev/null
fi
for i in $(seq 1 180); do grep -q "setup completed" ~/main.log && break; sleep 0.5; done   # main.py vraiment prêt
if ! grep -q "setup completed" ~/main.log; then echo "main.py n'est pas prêt : voir ~/main.log"; exit 1; fi
debut=$(wc -l < ~/main.log)
# La demande est renvoyée (jusqu'à 3 fois) si l'Arduino ne l'accuse pas : il peut finir de démarrer
for essai in 1 2 3; do
  python3 -c "import serial, time; s = serial.Serial('/dev/ttyUSB0', 115200); time.sleep(0.1); s.write(b'!REGLAGE $duree\n'); s.flush()"
  for i in $(seq 1 10); do tail -n +$((debut + 1)) ~/main.log | grep -q "# REGLAGE" && break 2; sleep 0.5; done
  echo "L'Arduino ne répond pas (essai $essai) : nouvel envoi..."
done
echo "Réglage demandé : chariot au centre, stylo en position d'écriture pendant environ $duree s, puis retour."
for i in $(seq 1 $(( (duree + 60) * 2 ))); do
  tail -n +$((debut + 1)) ~/main.log | grep -q "moteurs fin\|ARRET\|BLOQUE\|abandonnee\|REGLAGE impossible" && break
  sleep 0.5
done
tail -n +$((debut + 1)) ~/main.log | grep -v "# s " | grep -E "REGLAGE|reglage|moteurs fin|ARRET|BLOQUE|abandonnee" | cut -c1-120
tail -n +$((debut + 1)) ~/main.log | grep -q "moteurs fin" && echo "Terminé : stylo relevé, chariot revenu à l'origine." || echo "Pas de fin de mouvement : regarder ~/main.log (Arduino démarré ? interrupteur sur DYNAMIXEL ?)"
