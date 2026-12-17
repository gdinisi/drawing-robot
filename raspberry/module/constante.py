#Général
DEBUG = True


# Serial

PORT_ARDUINO = "/dev/ttyUSB0"
PORT_ARDUINO_DEV = "/dev/ttyACM0"
VITESSE = 115200
RLE_MIN_OCTETS = 7 # RLE_MIN_OCTETS dans controle_moteur.ino
MAX_POINTS = 800 # MAX_MOVEMENTS dans controle_moteur.ino
ECHANGER_XY_MEGA = True # x Mega = vers le bas de la photo, y Mega = vers la droite (test du 05/11)


#Cam

ID_CAM = 0
CAM_LARGEUR = 1280 # en 640 x 480 la webcam recadre : le cercle ne tient pas dans la photo
CAM_HAUTEUR = 720
NOM_PHOTO = "photo_cercle.jpg"
IMAGE_DEBUG = None # chemin d'une image de test, None = photo de la webcam

#Constante physique

DIAMETRE_CERCLE = 60
POSITION_CENTRE_CERCLE = (29.7,32.6) # Centre du cercle depuis l'origine (x droite, y bas sur la photo), cm ; corrigé d'après le pion du 05/11 12h28 (+3,0 cm à droite, 0,9 cm trop haut)
CENTRE_CERCLE_PIXEL_REF = (650, 435) # centre du cercle détecté sur la photo 1280 x 720 quand POSITION_CENTRE_CERCLE a été mesurée (ancienne arène, 05/11)
RAYON_CERCLE_PIXEL_REF = 503 # rayon intérieur de l'anneau (30 cm) sur la photo, même mesure : 30 / 503 cm par pixel
CERCLE_FIXE = False # True : la caméra étant vissée au robot, pixel -> robot est fixe (cercle de référence ci-dessus) et
                   # la détection du cercle ne sert plus ; False : cercle cherché sur chaque photo
# La caméra est fixée au robot : si le cercle apparaît ailleurs sur la photo, c'est le robot qui a bougé par rapport
# au cercle, et la position du centre vue depuis l'origine est corrigée d'autant (voir position_centre_cercle dans main.py).

TAILLE_CARRE = 25

TAILLE_FEUILLE_LONGUEUR = 29.7
TAILLE_FEUILLE_LARGEUR = 21

MARGE_DESSIN = 2
TOLERANCE_FEUILLE = 0.3 # écart accepté sur les dimensions mesurées de la feuille

# Reprise
NB_ESSAIS_PHOTO = 3


# Analyse calibrée de la photo (module/calibration.py)
ZONE_ROBOT = (-10, -10, 90, 90) # xmin, ymin, xmax, ymax (cm, repère du robot) de la vue redressée
PIXELS_PAR_CM = 5
SEUIL_SATURATION_FEUILLE = 45 # feuille blanche : saturation HSV basse (le carton est vers 100)
SEUIL_VALEUR_FEUILLE = 170 # et clarté haute
LARGEUR_HOUGH = 640 # largeur (px) de l'image réduite où l'on cherche le cercle
RAYON_CERCLE_MIN = 0.30 # rayon du cercle en fraction de la largeur de la photo (mesuré : 0,39 en 1280 x 720)
RAYON_CERCLE_MAX = 0.60
SEUIL_ANNEAU = 70 # gris en dessous duquel un pixel appartient à l'anneau noir
LONGUEUR_ANNEAU_MIN = 6 # pixels sombres d'affilée pour reconnaître l'anneau (pas un trait de stylo)
AFFINER_ANNEAU = False # ajustement sur le bord de l'anneau : faux quand l'anneau n'est visible que d'un côté (05/11)

# Croix tracées pour la calibration (cm, repère du robot), à ajuster à la zone atteignable
TAILLE_CROIX = 2
LIMITES_ROBOT = (0, 0, 65, 65) # xmin, ymin, xmax, ymax (cm) que le stylo peut atteindre : À MESURER
MOTIF_CALIBRATION = [(x, y) for y in (15, 30, 45) for x in (15, 30, 45)]
