#!/bin/bash
# Règle la force du stylo baissé, en direct et sans téléverser (valeurs gardées dans l'Arduino, même après coupure).
# Usage sur la Pi : ~/appui.sh <maintien mA> [départ mA] [approche mA]
#   maintien  = pression sur la feuille pendant le trait (après le contact)
#   départ    = force pour décoller le stylo de sa position haute (vaincre le frottement de départ)
#   approche  = force une fois le stylo en mouvement, jusqu'à la feuille : fixe la pression au contact
#   0 ou absent = inchangé
# Sans argument : affiche les valeurs actuelles.
if ! { [ -f ~/main.pid ] && kill -0 "$(cat ~/main.pid)" 2>/dev/null; }; then ~/relancer.sh > /dev/null; fi
for i in $(seq 1 180); do grep -q "setup completed" ~/main.log && break; sleep 0.5; done
debut=$(wc -l < ~/main.log)
python3 -c "import serial, time; s = serial.Serial('/dev/ttyUSB0', 115200); time.sleep(0.1); s.write(b'!APPUI ${1:-0} ${2:-0} ${3:-0}\n'); s.flush()"
for i in $(seq 1 10); do tail -n +$((debut + 1)) ~/main.log | grep -q "# APPUI" && break; sleep 0.5; done
tail -n +$((debut + 1)) ~/main.log | grep "# APPUI" | sed "s/.*# //" || true
tail -n +$((debut + 1)) ~/main.log | grep -q "# APPUI" || echo "Pas de réponse de l'Arduino (démarré ? interrupteur sur DYNAMIXEL ?)"
