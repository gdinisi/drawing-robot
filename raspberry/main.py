import fcntl
import os
import sys
import time

import serial
from module.constante import *

from module.setup import setup, closing, ouvrir_arduino, rouvrir_camera
from module.gestion_serial import *
from module.gestion_photo import prise_photo
from module.gestion_RLE import gestion_rle
from module.analyse_photo import analyse_photo_calibree, analyse_photo_feuille_cercle, dessiner_analyse
from module.calibration import charger_calibration, motif_calibration
from module.gestion_coordonee import coords_mvmt_vers_cercle, coords_cercle_vers_reel, encoder_coords


def log(*strings):
  # On convertit chaque argument en chaîne (str) pour éviter l'erreur avec .join()
  string = " ".join(map(str, strings))
  horodatage = time.strftime("%H:%M:%S") + f".{int(time.time() * 1000) % 1000:03d}"
  print((horodatage + " " + string + "\n") * DEBUG, end="")


FICHIER_DUREE_REGLAGE = os.path.expanduser("~/reglage_duree")


def position_centre_cercle(H_cercle):
    """Centre du cercle vu depuis l'origine du chariot (cm, x droite, y bas), corrigé du déplacement du cercle sur la
    photo par rapport à CENTRE_CERCLE_PIXEL_REF. H_cercle : pixels -> cm du repère du cercle (k = cm par pixel)."""
    k = H_cercle[0][0]
    cx = -H_cercle[0][2] / k
    cy = H_cercle[1][2] / k
    dx = (cx - CENTRE_CERCLE_PIXEL_REF[0]) * k
    dy = (cy - CENTRE_CERCLE_PIXEL_REF[1]) * k
    position = (POSITION_CENTRE_CERCLE[0] + dx, POSITION_CENTRE_CERCLE[1] + dy)
    log("[gestion coords] centre du cercle", f"({position[0]:.1f}, {position[1]:.1f}) cm depuis l'origine,",
        f"cercle décalé de ({dx:+.1f}, {dy:+.1f}) cm sur la photo")
    return position


def calculer_coordonnees(cam, string_rle):
    """De l'image RLE à la chaîne envoyée à la Mega. La photo est reprise si la feuille n'est pas trouvée."""
    if string_rle.strip().upper().startswith("ALLER"):
        # test de direction : "ALLER x y" (cm) = aller au point stylo levé, puis la Mega revient à l'origine
        _, x, y = string_rle.split()
        log("[test] aller en", x, y)
        return encoder_coords([(float(x), float(y), 0)])
    if string_rle.strip().upper().startswith("REGLAGE"):
        # Réglage du stylo : chariot au centre du cercle, stylo en position d'écriture pendant environ 10 s
        # (petits allers-retours de 0,2 mm, stylo baissé, environ 0,11 s chacun), puis la Mega revient seule à l'origine.
        cx, cy = POSITION_CENTRE_CERCLE
        log("[reglage] stylo baissé au centre", cx, cy)
        # durée : « REGLAGE <s> » ou fichier ~/reglage_duree écrit par tools/reglage.sh (10 s par défaut)
        mots = string_rle.split()
        duree = 10.0
        try:
            if len(mots) > 1:
                duree = float(mots[1])
            elif os.path.exists(FICHIER_DUREE_REGLAGE):
                duree = float(open(FICHIER_DUREE_REGLAGE).read())
        except ValueError:
            pass
        nb = max(10, min(MAX_POINTS - 2, int(duree * 9)))   # environ 0,11 s par petit aller-retour
        log("[reglage] stylo en position d'écriture pendant environ", round(nb / 9), "s")
        attente = [(cx + 0.02 * (i % 2), cy, 1) for i in range(nb)]
        return encoder_coords([(cx, cy, 0)] + attente + [(cx, cy, 1)])
    if string_rle.strip().upper().startswith("CROIX"):
        # repère : "CROIX x y" (cm) = croix de 2 cm tracée au point, pour mesurer où il tombe vraiment
        _, x, y = string_rle.split()
        x, y = float(x), float(y)
        log("[test] croix en", x, y)
        return encoder_coords([(x - 1, y, 0), (x + 1, y, 1), (x, y - 1, 0), (x, y + 1, 1)])
    if string_rle.strip().upper() == "CALIBRATION":
        log("[calibration] tracé des croix de calibration")
        return encoder_coords(motif_calibration())

    taille, coords_mvmt = gestion_rle(string_rle)
    log("[analyse RLE]", taille, len(coords_mvmt), "points")
    H = charger_calibration()
    log("[analyse photo]", "caméra calibrée" if H is not None else "méthode du cercle")

    derniere_erreur = None
    for essai in range(1, NB_ESSAIS_PHOTO + 1):
        try:
            prise_photo(cam, NOM_PHOTO)
            if H is not None:
                coins_carre, cote = analyse_photo_calibree(NOM_PHOTO, H)
                dessiner_analyse(NOM_PHOTO, H, coins_carre, "analyse_" + NOM_PHOTO)
            else:
                coins_carre, cote, H_cercle = analyse_photo_feuille_cercle(NOM_PHOTO, DIAMETRE_CERCLE)
                centre_cercle = position_centre_cercle(H_cercle)
                dessiner_analyse(NOM_PHOTO, H_cercle, coins_carre, "analyse_" + NOM_PHOTO)
            log("[analyse photo]", coins_carre.tolist())
            break
        except Exception as e:
            derniere_erreur = e
            log("[analyse photo] essai", essai, str(e))
            if "webcam" in str(e):            # webcam débranchée puis rebranchée : on la rouvre
                rouvrir_camera(cam)
    else:
        raise derniere_erreur

    coords_mvmt_carre = coords_mvmt_vers_cercle(taille, coords_mvmt, coins_carre, MARGE_DESSIN)
    if H is not None:
        coords_mvmt_reel = coords_mvmt_carre   # déjà dans le repère du robot
    else:
        coords_mvmt_reel = coords_cercle_vers_reel(coords_mvmt_carre, centre_cercle)

    xmin, ymin, xmax, ymax = LIMITES_ROBOT
    hors_zone = [(x, y) for x, y, _ in coords_mvmt_reel if not (xmin <= x <= xmax and ymin <= y <= ymax)]
    if hors_zone:
        raise Exception(f"{len(hors_zone)} points hors de la zone atteignable, par exemple {hors_zone[0]}")
    if len(coords_mvmt_reel) > MAX_POINTS:
        log("[gestion coords] ATTENTION :", len(coords_mvmt_reel), "points, la Mega n'en garde que", MAX_POINTS)
    return encoder_coords(coords_mvmt_reel)


def verrouiller():
    """Un seul main.py à la fois : deux programmes sur le même câble se partagent les caractères et déchirent les
    images (constaté le 05/11). Renvoie le verrou (à garder ouvert) ou quitte si un autre main.py tourne déjà."""
    verrou = open("/tmp/robot_main.lock", "w")
    try:
        fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("main.py tourne déjà (lancé par ~/relancer.sh ou ~/reglage.sh) : ne pas le lancer une 2e fois.")
        print("Pour le redémarrer : ~/relancer.sh      Journal : tail -f ~/main.log")
        sys.exit(1)
    return verrou


def main():
    verrou = verrouiller()
    log("[main]", "lancement du programme")
    arduino, cam = setup()
    log("[main]", "setup completed")

    try:
        while True:
            try:
                string_rle = lecture_serial(arduino)
            except (serial.SerialException, OSError) as e:
                # câble débranché, Arduino redémarré... : on rouvre le port au lieu de planter
                log("[main] liaison avec l'Arduino perdue :", str(e), "- reconnexion")
                try:
                    arduino.close()
                except Exception:
                    pass
                time.sleep(1)
                arduino = ouvrir_arduino()
                log("[main] liaison rétablie")
                continue
            if string_rle.startswith("#"):
                log("[mega]", string_rle)   # diagnostic de la Mega, pas une image
                if string_rle.startswith("# moteurs demarrage"):
                    log("[mega] ATTENTION : la Mega vient de (re)démarrer, son origine = position actuelle du chariot")
                continue
            if len(string_rle) < RLE_MIN_OCTETS:
                continue  # parasite, la Mega ne répond rien non plus
            log("[lecture serial]", string_rle)
            try:
                string_serial = calculer_coordonnees(cam, string_rle)
                log("[ecriture serial]", string_serial)
                ecriture_serial(arduino, string_serial)
                log("[main] coordonnees envoyees, en attente d'une nouvelle string RLE")
            except Exception as e:
                log("[main] image abandonnee :", str(e))
                try:
                    ecriture_serial(arduino, "")  # ligne vide : la Mega reprend tout de suite
                except (serial.SerialException, OSError):
                    pass
    except KeyboardInterrupt:
        log("[main]", "Fin du programme !")
    finally:
        closing(arduino, cam)


if __name__ == "__main__":
    main()
