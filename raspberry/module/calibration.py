"""Calibration de la caméra : passage des pixels de la photo aux coordonnées du robot (cm).

La caméra est fixée au robot : une fois calibrée, la correspondance pixel -> robot ne change plus,
tant que la caméra ne bouge pas et que le chariot démarre toujours au même endroit (origine).

Procédure (voir LISEZMOI.md) :
  1. le robot trace des croix aux points MOTIF_CALIBRATION (envoyer la chaîne "CALIBRATION" à la Mega
     à la place d'une image RLE, comme une image) ;
  2. photo de la zone, chariot revenu à l'origine ;
  3. relever le pixel du centre de chaque croix, dans le même ordre, puis :
     python3 -m module.calibration <photo> x1,y1 x2,y2 ...
"""

import json
import os
import sys

import numpy as np
import cv2

try:
    from module.constante import *
except ImportError:
    from constante import *

FICHIER_CALIBRATION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calibration_camera.json")


def motif_calibration():
    """Coordonnées (x, y, stylo) des croix de calibration, au format attendu par encoder_coords."""
    demi = TAILLE_CROIX / 2
    coords = []
    for (x, y) in MOTIF_CALIBRATION:
        coords += [(x - demi, y, 0), (x + demi, y, 1), (x, y - demi, 0), (x, y + demi, 1)]
    return coords


def charger_calibration():
    """Renvoie la matrice H (pixels -> cm robot), ou None si la caméra n'est pas calibrée."""
    if not os.path.exists(FICHIER_CALIBRATION):
        return None
    with open(FICHIER_CALIBRATION) as f:
        donnees = json.load(f)
    if tuple(donnees["resolution"]) != (CAM_LARGEUR, CAM_HAUTEUR):
        raise Exception(f"Calibration faite en {donnees['resolution']}, caméra réglée en {CAM_LARGEUR}x{CAM_HAUTEUR} : recalibrer.")
    return np.array(donnees["H"], dtype=np.float64)


def pixels_vers_robot(H, points_px):
    pts = np.asarray(points_px, dtype=np.float64).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(pts, H).reshape(-1, 2)


def calculer_calibration(points_px, points_robot, resolution):
    """Homographie pixels -> robot à partir d'au moins 4 points ; renvoie H et l'erreur de chaque point (cm)."""
    px = np.asarray(points_px, dtype=np.float64)
    rb = np.asarray(points_robot, dtype=np.float64)
    if len(px) != len(rb) or len(px) < 4:
        raise ValueError("Il faut au moins 4 points, autant de pixels que de croix.")
    H, _ = cv2.findHomography(px, rb, 0)
    erreurs = np.linalg.norm(pixels_vers_robot(H, px) - rb, axis=1)
    with open(FICHIER_CALIBRATION, "w") as f:
        json.dump({"resolution": list(resolution), "points_pixels": px.tolist(),
                   "points_robot": rb.tolist(), "H": H.tolist(),
                   "erreurs_cm": [round(e, 3) for e in erreurs]}, f, indent=2)
    return H, erreurs


if __name__ == "__main__":
    photo = cv2.imread(sys.argv[1])
    if photo is None:
        sys.exit(f"Photo introuvable : {sys.argv[1]}")
    hauteur, largeur = photo.shape[:2]
    points_px = [tuple(float(v) for v in arg.split(",")) for arg in sys.argv[2:]]
    H, erreurs = calculer_calibration(points_px, MOTIF_CALIBRATION[:len(points_px)], (largeur, hauteur))
    for (x, y), e in zip(MOTIF_CALIBRATION, erreurs):
        print(f"croix ({x:5.1f}, {y:5.1f}) cm : écart {e * 10:.1f} mm")
    print("Calibration enregistrée dans", FICHIER_CALIBRATION)
