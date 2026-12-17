"""Joue le rôle du jury : envoie une image RLE à la Mega par le câble USB-TTL branché sur Serial1.

Usage (depuis un ordinateur relié au câble TTL, pyserial et Pillow installés) :
    python envoyer_rle.py <port> <image.png | fichier.rle | "COMMANDE">

Exemples :
    python envoyer_rle.py /dev/cu.usbserial-FTFMF5X5 ../examples/horses.png   (Mac)
    python envoyer_rle.py COM5 ../examples/horses.rle                          (Windows)
    python envoyer_rle.py /dev/cu.usbserial-FTFMF5X5 "CROIX 30 30"                    (commande de test)

Une image est convertie au format du cours : largeur:hauteur:couleur:n1:n2:...
(couleur du premier pixel, 1 = noir ; pixel noir = gris < 128).
Commandes de test acceptées par la Pi : "ALLER x y", "CROIX x y", "CALIBRATION" (cm depuis l'origine,
x vers la droite de la photo, y vers le bas). Attendre la fin d'un dessin avant d'envoyer la suite.
"""

import os
import sys
import time

import serial

VITESSE = 115200   # BAUD_RLE dans controle_moteur.ino


def image_vers_rle(chemin):
    from PIL import Image
    img = Image.open(chemin).convert("L")
    largeur, hauteur = img.size
    pixels = [1 if p < 128 else 0 for p in img.getdata()]
    runs, couleur, compte = [], pixels[0], 0
    for p in pixels:
        if p == couleur:
            compte += 1
        else:
            runs.append(str(compte))
            couleur, compte = p, 1
    runs.append(str(compte))
    return f"{largeur}:{hauteur}:{pixels[0]}:" + ":".join(runs)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    port, quoi = sys.argv[1], sys.argv[2]
    if quoi.lower().endswith((".png", ".bmp", ".jpg", ".jpeg", ".gif")):
        message = image_vers_rle(quoi)
    elif os.path.exists(quoi):
        message = open(quoi).read().strip()
    else:
        message = quoi
    with serial.Serial(port, VITESSE, timeout=0.5) as lien:
        time.sleep(0.3)
        lien.write(message.encode() + b"\n")
        lien.flush()
    print(f"Envoyé ({len(message)} octets) : {message[:60]}{'...' if len(message) > 60 else ''}")


if __name__ == "__main__":
    main()
