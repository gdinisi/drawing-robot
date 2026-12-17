import os
import cv2
import numpy as np
np.set_printoptions(threshold=np.inf)

try : 
    from module.constante import *
except:
    from constante import *

def load_and_preprocess(image_path, max_dim=1000):
    if IMAGE_DEBUG and __name__ != "__main__":
        img=cv2.imread(IMAGE_DEBUG)
    else:
        img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Impossible de charger l'image : {image_path}")

    height, width = img.shape[:2]
    if max(height, width) > max_dim:
        scale = max_dim / max(height, width)
        img = cv2.resize(img, (0, 0), fx=scale, fy=scale)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    blur = cv2.GaussianBlur(gray, (7, 7), 0)
    return img, gray, hsv, blur

def detect_circle(blur_img):
    """Cercle de la zone : recherche sur une image réduite à LARGEUR_HOUGH pixels et seulement pour des rayons
    plausibles (HoughCircles sur toute l'image et tous les rayons prenait 26 s sur la Pi). Renvoie (cx, cy, r)
    dans l'échelle de blur_img."""
    f = LARGEUR_HOUGH / blur_img.shape[1]
    petit = cv2.resize(blur_img, (0, 0), fx=f, fy=f, interpolation=cv2.INTER_AREA)
    largeur = petit.shape[1]
    circles = cv2.HoughCircles(
        petit, cv2.HOUGH_GRADIENT, dp=1, minDist=largeur,
        param1=50, param2=30,
        minRadius=int(RAYON_CERCLE_MIN * largeur), maxRadius=int(RAYON_CERCLE_MAX * largeur)
    )
    if circles is None:
        return None
    cx, cy, r = circles[0][0] / f
    return np.array([cx, cy, r])

def affiner_cercle_anneau(gray, cercle):
    """Ajuste le cercle sur le bord intérieur de l'anneau noir : le long de rayons partant du centre trouvé, premier
    passage durable au sombre ; cercle des moindres carrés sur ces points, points aberrants retirés. Plus fiable que
    HoughCircles quand l'anneau n'est visible que sur une partie de la photo (bord du plateau, fils, tiges ailleurs).
    Renvoie (cx, cy, r) ou le cercle d'entrée si trop peu de points."""
    cx, cy, r = cercle
    h, w = gray.shape
    sombre = gray < SEUIL_ANNEAU
    points, angles = [], []
    for a in np.radians(np.arange(0, 360, 2)):
        ca, sa = np.cos(a), np.sin(a)
        compte = 0
        for rr in np.arange(0.80 * r, 1.20 * r, 1.0):
            x, y = int(round(cx + rr * ca)), int(round(cy + rr * sa))
            if not (0 <= x < w and 0 <= y < h):
                break
            compte = compte + 1 if sombre[y, x] else 0
            if compte >= LONGUEUR_ANNEAU_MIN:          # au moins quelques pixels sombres d'affilée : l'anneau
                points.append((cx + (rr - compte + 1) * ca, cy + (rr - compte + 1) * sa))
                angles.append(a)
                break
    if len(points) < 30:
        return cercle
    p = np.array(points)
    for _ in range(3):                                   # cercle des moindres carrés (Kasa), puis rejet des écarts
        A = np.column_stack([2 * p[:, 0], 2 * p[:, 1], np.ones(len(p))])
        b = (p ** 2).sum(axis=1)
        (fx, fy, c), *_ = np.linalg.lstsq(A, b, rcond=None)
        fr = np.sqrt(c + fx ** 2 + fy ** 2)
        residus = np.abs(np.hypot(p[:, 0] - fx, p[:, 1] - fy) - fr)
        garde = residus < max(3.0, 2.5 * np.median(residus))
        if garde.all() or garde.sum() < 30:
            break
        p = p[garde]
    if not (0.85 * r < fr < 1.15 * r):
        return cercle
    return np.array([fx, fy, fr])


def detect_marked_rectangle(gray_img, circle_px):
  cx_px, cy_px, r_px = circle_px

  # 1. Détection des contours sur l'image brute (évite l'effet de bord du masque)
  blurred = cv2.GaussianBlur(gray_img, (5, 5), 0)
  edges = cv2.Canny(blurred, 50, 150)

  # 2. Création du masque circulaire
  circle_mask = np.zeros_like(gray_img)
  cv2.circle(circle_mask, (cx_px, cy_px), int(r_px * 0.95), 255, -1)

  # 3. On ne garde QUE les contours situés À L'INTÉRIEUR du cercle
  edges_inside = cv2.bitwise_and(edges, edges, mask=circle_mask)

  # (Optionnel) Fermer les petits espaces dans les traits du rectangle
  kernel = np.ones((3, 3), np.uint8)
  closed_edges = cv2.morphologyEx(edges_inside, cv2.MORPH_CLOSE, kernel)

  # 4. Recherche des contours finaux
  contours, _ = cv2.findContours(
      closed_edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
  )
  if not contours:
    return None

  # Récupération du plus grand contour (qui sera votre rectangle à l'intérieur)
  largest_contour = max(contours, key=cv2.contourArea)
  rect = cv2.minAreaRect(largest_contour)

  return rect  # Renvoie la structure minAreaRect

def convert_to_real_coordinates(rect, circle_px, diametre_reel):
    cx_px, cy_px, r_px = circle_px
    rayon_reel = diametre_reel / 2.0
    echelle = rayon_reel / r_px

    # Extraire centre, dimensions et angle du rectangle en pixels
    (cx_r_px, cy_r_px), (w_px, h_px), angle = rect

    # Dimensions réelles
    w_r = w_px * echelle
    h_r = h_px * echelle

    # Centre réel
    cx_r = (cx_r_px - cx_px) * echelle
    cy_r = (cy_px - cy_r_px) * echelle

    # Coins du rectangle orienté
    box_px = cv2.boxPoints(rect)
    coins_reels = []
    for pt in box_px:
        x_r = (pt[0] - cx_px) * echelle
        y_r = (cy_px - pt[1]) * echelle
        coins_reels.append((x_r, y_r))

    coins_reels = np.array(coins_reels)
    center = np.mean(coins_reels, axis=0)
    angles = np.arctan2(coins_reels[:, 1] - center[1], coins_reels[:, 0] - center[0])
    rect_corners_sorted = coins_reels[np.argsort(-angles)]
    
    return rect_corners_sorted, (cx_r, cy_r), (w_r, h_r), angle, rayon_reel

def verifier_taille_feuille(size_real):
    """Refuse une détection dont les dimensions ne ressemblent pas à un A4 (une photo sans feuille passe sinon)."""
    petit, grand = sorted(size_real)
    if petit <= 0 or not 1.25 <= grand / petit <= 1.55:    # A4 : 1,414
        raise Exception(f"Erreur : feuille de {petit:.1f} x {grand:.1f} cm, ce n'est pas un A4.")
    for mesure, attendu in ((petit, TAILLE_FEUILLE_LARGEUR), (grand, TAILLE_FEUILLE_LONGUEUR)):
        if abs(mesure - attendu) > TOLERANCE_FEUILLE * attendu:
            raise Exception(f"Erreur : feuille de {petit:.1f} x {grand:.1f} cm, ce n'est pas un A4.")


def get_largest_aligned_square_inside(center_real, size_real, angle_deg):
    """
    Calcule le plus grand carré aligné sur les axes (X, Y)
    strictement INCLUS à l'intérieur du rectangle orienté (feuille).
    """
    cx, cy = center_real
    w, h = size_real

    # Angle en radians
    rad = np.radians(angle_deg)
    cos_a = abs(np.cos(rad))
    sin_a = abs(np.sin(rad))

    # Les 4 droites des bords du rectangle sont à une distance w/2 et h/2 du centre.
    # Pour un carré centré en (cx, cy) de demi-côté 'half', la condition pour que 
    # les 4 coins (cx ± half, cy ± half) restent dans le rectangle orienté s'écrit :
    # half * cos_a + half * sin_a <= w / 2   ET   half * sin_a + half * cos_a <= h / 2
    
    # Demi-côté maximal autorisé par les 2 paires de bords du rectangle
    max_half_w = (w / 2.0) / (cos_a + sin_a)
    max_half_h = (h / 2.0) / (cos_a + sin_a)

    # On prend la contrainte la plus stricte
    half = min(max_half_w, max_half_h)
    square_side = half*2
    # Définition des 4 coins du carré aligné sur X, Y
    square_corners = np.array([
        [cx - half, cy + half],  # Haut-Gauche
        [cx + half, cy + half],  # Haut-Droit
        [cx + half, cy - half],  # Bas-Droit
        [cx - half, cy - half]   # Bas-Gauche
    ])

    return square_corners, square_side


    """
    Parse une chaîne RLE au format "hauteur:largeur:l0:l1:l2:l3..."
    
    :param rle_string: Chaîne de caractères RLE séparée par des ':'
    :return: (rle_data, shape) compatible avec le reste du code
    """
    tokens = [int(val) for val in rle_string.strip().split(':')]
    
    # 1. Extraire la taille
    height = tokens[0]
    width = tokens[1]
    shape = (height, width)
    
    # 2. Extraire la liste des longueurs (counts)
    rle_data = tokens[2:]
    
    return rle_data, shape

def plot_geometry(rayon_reel, rect_reels, square_reels, square_side, rle_data=None, rle_shape=None):
    import matplotlib.pyplot as plt
    """
    Affiche le graphique X, Y avec le cercle, la feuille (rectangle),
    le carré inscrit et l'image RLE plaquée dans le carré si fournie.
    """
    fig, ax = plt.subplots(figsize=(8, 8))

    # 1. Cercle
    cercle_plot = plt.Circle((0, 0), rayon_reel, color='black', fill=False, linewidth=2, label='Cercle intérieur')
    ax.add_patch(cercle_plot)

    # 2. Rectangle Orange (Feuille)
    rect_plot = np.vstack([rect_reels, rect_reels[0]])
    ax.plot(rect_plot[:, 0], rect_plot[:, 1], color='darkorange', linewidth=2, label='Feuille (Rectangle)')
    ax.fill(rect_plot[:, 0], rect_plot[:, 1], color='orange', alpha=0.3)

    # 3. Carré aligné inscrit (Bleu)
    square_plot = np.vstack([square_reels, square_reels[0]])
    ax.plot(square_plot[:, 0], square_plot[:, 1], color='blue', linewidth=2, linestyle='--', label=f'Carré intérieur ({square_side:.1f}x{square_side:.1f})')

    # 4. Affichage de l'image RLE dans le carré (si fournie)
    if rle_data is not None and rle_shape is not None:
        rle_img = decode_rle(rle_data, rle_shape)
        
        # Emprise spatiale du carré dans le repère X, Y
        # square_reels : [Haut-Gauche, Haut-Droit, Bas-Droit, Bas-Gauche]
        x_min, x_max = square_reels[0][0], square_reels[1][0]
        y_min, y_max = square_reels[2][1], square_reels[0][1]

        # Affichage de l'image matricielle dans les limites [x_min, x_max, y_min, y_max]
        ax.imshow(
            rle_img, 
            cmap='Blues', 
            alpha=0.6, 
            extent=[x_min, x_max, y_min, y_max], 
            origin='upper'
        )
    else:
        ax.fill(square_plot[:, 0], square_plot[:, 1], color='blue', alpha=0.2)

    # Points des coins du carré
    ax.scatter(square_reels[:, 0], square_reels[:, 1], color='blue', zorder=5, s=35)
    for i, (x, y) in enumerate(square_reels, 1):
        ax.annotate(f" S{i}({x:.1f}, {y:.1f})", (x, y), fontsize=9, color='darkblue', fontweight='bold')

    # Origine (0,0)
    ax.scatter([0], [0], color='black', marker='+', s=100, linewidth=2, label='Centre (0,0)')

    # Configuration du graphique
    limite = rayon_reel * 1.25
    ax.set_xlim(-limite, limite)
    ax.set_ylim(-limite, limite)
    ax.set_aspect('equal')
    ax.grid(True, linestyle='--', alpha=0.6)
    ax.set_xlabel("X (unités réelles)")
    ax.set_ylabel("Y (unités réelles)")
    ax.set_title("Carré Max Inscrit et Image RLE au Repère Cartésien")
    ax.legend(loc='upper right')

    plt.show()

# ===================== Méthode calibrée (caméra calibrée, voir module/calibration.py) =====================

def masque_blanc(img):
    """Pixels de la feuille : peu saturés et clairs (le carton est saturé, l'anneau est sombre)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    masque = ((hsv[:, :, 1] < SEUIL_SATURATION_FEUILLE) & (hsv[:, :, 2] > SEUIL_VALEUR_FEUILLE)).astype(np.uint8) * 255
    return cv2.morphologyEx(masque, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))


derniere_feuille = None


def orientation_bords(points):
    """Angle (rad, entre 0 et 90°) des bords d'un rectangle à partir de points de ses bords : pour le bon angle,
    les points de chaque bord se projettent tous au même endroit (histogramme le plus concentré)."""
    meilleur, meilleur_score = 0.0, -1
    pts = points.astype(np.float64)
    for angle in np.radians(np.arange(0, 90, 0.5)):
        score = 0
        for direction in ((np.cos(angle), np.sin(angle)), (-np.sin(angle), np.cos(angle))):
            proj = np.round(pts @ np.array(direction)).astype(np.int64)
            score += np.sum(np.bincount(proj - proj.min()) ** 2)
        if score > meilleur_score:
            meilleur, meilleur_score = angle, score
    return meilleur


def reconstruire_feuille(feuille, visible):
    """Rectangle exact de TAILLE_FEUILLE_LARGEUR x TAILLE_FEUILLE_LONGUEUR (cm) posé sur la feuille vue.

    feuille : masque de la partie visible de la feuille (vue redressée, PIXELS_PAR_CM pixels par cm).
    Seuls les bords vrais de la feuille comptent (pas ceux créés par le bord de la photo) : un côté coupé
    est prolongé de la taille connue de la feuille. Renvoie les 4 coins (pixels de la vue)."""
    largeur = TAILLE_FEUILLE_LARGEUR * PIXELS_PAR_CM
    longueur = TAILLE_FEUILLE_LONGUEUR * PIXELS_PAR_CM
    tolerance = TOLERANCE_FEUILLE * longueur

    contours, _ = cv2.findContours(feuille, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contour = max(contours, key=cv2.contourArea).reshape(-1, 2)
    pres_du_bord = cv2.dilate((visible == 0).astype(np.uint8), np.ones((7, 7), np.uint8))
    vrais = contour[pres_du_bord[contour[:, 1], contour[:, 0]] == 0]   # points des vrais bords
    if len(vrais) < 5 * PIXELS_PAR_CM:
        raise Exception("Erreur : trop peu de bords de feuille visibles.")

    # Orientation : l'angle où les vrais bords se projettent en pics les plus nets (minAreaRect se trompe
    # quand un côté est coupé, il s'aligne alors sur le bord de la photo)
    a = orientation_bords(vrais)
    axes = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    lignes, colonnes = np.nonzero(feuille)
    tout = np.stack([colonnes, lignes], axis=1) @ axes.T          # toute la partie visible
    bords = vrais @ axes.T

    seuil = 0.5 * PIXELS_PAR_CM          # un côté est vrai s'il porte au moins 3 cm de bord vrai
    longueur_min = 3 * PIXELS_PAR_CM
    cotes = []
    for k in range(2):
        mini, maxi = tout[:, k].min(), tout[:, k].max()
        bas_vrai = np.sum(bords[:, k] < mini + seuil) >= longueur_min
        haut_vrai = np.sum(bords[:, k] > maxi - seuil) >= longueur_min
        cotes.append((mini, maxi, bas_vrai, haut_vrai))

    etendues = [maxi - mini for mini, maxi, _, _ in cotes]
    complets = [b and h for _, _, b, h in cotes]
    # Quel axe porte la longueur : un axe complet se mesure, sinon la plus grande étendue visible
    if complets[0]:
        long0 = abs(etendues[0] - longueur) < abs(etendues[0] - largeur)
    elif complets[1]:
        long0 = not abs(etendues[1] - longueur) < abs(etendues[1] - largeur)
    else:
        long0 = etendues[0] >= etendues[1]
    tailles = (longueur, largeur) if long0 else (largeur, longueur)

    bornes = []
    for (mini, maxi, bas_vrai, haut_vrai), taille, etendue in zip(cotes, tailles, etendues):
        if etendue > taille + tolerance:
            raise Exception(f"Erreur : objet de {etendue / PIXELS_PAR_CM:.1f} cm de côté, plus grand que la feuille.")
        if bas_vrai and haut_vrai:
            if abs(etendue - taille) > tolerance:
                raise Exception(f"Erreur : côté de {etendue / PIXELS_PAR_CM:.1f} cm au lieu de {taille / PIXELS_PAR_CM:.1f}.")
            milieu = (mini + maxi) / 2
            bornes.append((milieu - taille / 2, milieu + taille / 2))
        elif bas_vrai:
            bornes.append((mini, mini + taille))
        elif haut_vrai:
            bornes.append((maxi - taille, maxi))
        else:
            milieu = (mini + maxi) / 2
            bornes.append((milieu - taille / 2, milieu + taille / 2))

    (u0, u1), (v0, v1) = bornes
    coins_uv = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])
    return coins_uv @ axes            # retour au repère de la vue


def analyse_photo_calibree(image_path, H, zone=None, rayon_max=None):
    """Trouve la feuille et renvoie les 4 coins [x, y] (cm, repère du robot) du plus grand carré aligné
    sur les axes du robot qui tient dans la partie visible de la feuille, et son côté.

    La photo est redressée vue de dessus dans le repère du robot (1 pixel = 1 / PIXELS_PAR_CM cm) :
    la perspective, la rotation de la caméra et une feuille coupée par le bord de la photo sont pris en compte."""
    img = cv2.imread(IMAGE_DEBUG if IMAGE_DEBUG else image_path)
    if img is None:
        raise FileNotFoundError(f"Impossible de charger l'image : {image_path}")

    xmin, ymin, xmax, ymax = zone if zone else ZONE_ROBOT
    largeur = int((xmax - xmin) * PIXELS_PAR_CM)
    hauteur = int((ymax - ymin) * PIXELS_PAR_CM)
    # cm robot -> pixel de la vue redressée (y du robot vers le haut de la vue)
    vers_vue = np.array([[PIXELS_PAR_CM, 0, -xmin * PIXELS_PAR_CM],
                         [0, -PIXELS_PAR_CM, ymax * PIXELS_PAR_CM],
                         [0, 0, 1]])
    M = vers_vue @ H
    masque = cv2.warpPerspective(masque_blanc(img), M, (largeur, hauteur), flags=cv2.INTER_NEAREST)
    visible = cv2.warpPerspective(np.full(img.shape[:2], 255, np.uint8), M, (largeur, hauteur), flags=cv2.INTER_NEAREST)
    if rayon_max:   # on ne garde que l'intérieur du cercle (le bois du cadre est clair aussi)
        dans_cercle = np.zeros_like(masque)
        cv2.circle(dans_cercle, (int(-xmin * PIXELS_PAR_CM), int(ymax * PIXELS_PAR_CM)), int(rayon_max * PIXELS_PAR_CM), 255, -1)
        masque &= dans_cercle
        visible &= dans_cercle

    aire_a4 = TAILLE_FEUILLE_LONGUEUR * TAILLE_FEUILLE_LARGEUR * PIXELS_PAR_CM ** 2
    n, etiquettes, stats, _ = cv2.connectedComponentsWithStats(masque)
    candidats = []
    for i in np.argsort(-stats[1:, cv2.CC_STAT_AREA]) + 1:          # du plus grand au plus petit
        aire = stats[i, cv2.CC_STAT_AREA]
        if not 0.25 * aire_a4 < aire < 1.3 * aire_a4:
            continue
        partie = (etiquettes == i).astype(np.uint8)
        coupee = bool((cv2.dilate(partie, np.ones((5, 5), np.uint8)) & (visible == 0)).any())
        try:
            coins_feuille = reconstruire_feuille(partie, visible)
        except Exception as e:
            print("[analyse photo] objet écarté :", e)
            continue
        candidats.append((coins_feuille, coupee, aire))
        break
    if not candidats:
        raise Exception("Erreur : Feuille introuvable.")
    coins_feuille, coupee, aire = candidats[0]
    if coupee:
        print(f"[analyse photo] feuille coupée par le bord de la photo ({aire / aire_a4:.0%} visible) : complétée à "
              f"{TAILLE_FEUILLE_LARGEUR} x {TAILLE_FEUILLE_LONGUEUR} cm")
    else:
        print(f"[analyse photo] feuille entière, ramenée à {TAILLE_FEUILLE_LARGEUR} x {TAILLE_FEUILLE_LONGUEUR} cm")

    global derniere_feuille   # pour l'image de contrôle (cm, même repère que les coins du carré)
    derniere_feuille = np.array([[xmin + u / PIXELS_PAR_CM, ymax - v / PIXELS_PAR_CM] for u, v in coins_feuille])

    # La feuille est le rectangle exact (aussi dans la partie cachée), limité à la zone de la vue / du cercle
    feuille_entiere = np.zeros_like(masque)
    cv2.fillPoly(feuille_entiere, [np.round(coins_feuille).astype(np.int32)], 1)
    if rayon_max:
        feuille_entiere &= (dans_cercle > 0).astype(np.uint8)
    etiquettes = feuille_entiere
    i = 1

    # Plus grand carré aligné dans la feuille : distance « échiquier » au bord = demi-côté du carré centré là
    feuille = np.pad((etiquettes == i).astype(np.uint8), 1)
    distance = cv2.distanceTransform(feuille, cv2.DIST_C, 3)[1:-1, 1:-1]
    v, u = np.unravel_index(np.argmax(distance), distance.shape)
    demi = (distance[v, u] - 0.5) / PIXELS_PAR_CM
    x_centre = xmin + (u + 0.5) / PIXELS_PAR_CM
    y_centre = ymax - (v + 0.5) / PIXELS_PAR_CM
    coins = np.array([[x_centre - demi, y_centre + demi], [x_centre + demi, y_centre + demi],
                      [x_centre + demi, y_centre - demi], [x_centre - demi, y_centre - demi]])
    return coins, 2 * demi


def analyse_photo_feuille_cercle(image_path, diametre_reel):
    """Méthode de l'équipe (repère du cercle, y vers le haut, échelle donnée par le cercle),
    avec la détection de la feuille par sa couleur blanche : renvoie les 4 coins du carré, son côté et H."""
    if CERCLE_FIXE:
        # Caméra vissée au robot : le cercle de référence donne la correspondance pixel -> cm, sans détection
        cx, cy = CENTRE_CERCLE_PIXEL_REF
        r = RAYON_CERCLE_PIXEL_REF
    else:
        img, gray, hsv, blur = load_and_preprocess(image_path)
        circle_px = detect_circle(blur)
        if circle_px is None:
            raise Exception("Erreur : Aucun cercle détecté.")
        original = cv2.imread(IMAGE_DEBUG if IMAGE_DEBUG else image_path)
        f = original.shape[1] / img.shape[1]          # load_and_preprocess réduit l'image
        gris = cv2.GaussianBlur(cv2.cvtColor(original, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        cx, cy, r = np.asarray(circle_px, dtype=float) * f
        if AFFINER_ANNEAU:
            cx, cy, r = affiner_cercle_anneau(gris, np.array([cx, cy, r]))   # detect_circle travaille à l'échelle de load_and_preprocess
    rayon = diametre_reel / 2.0
    k = rayon / r                                   # cm par pixel
    H = np.array([[k, 0, -cx * k], [0, -k, cy * k], [0, 0, 1]])
    print(f"[analyse photo] cercle {'de référence' if CERCLE_FIXE else 'détecté'} : centre ({cx:.0f}, {cy:.0f}) px, rayon {r:.0f} px")
    coins, cote = analyse_photo_calibree(image_path, H, zone=(-rayon - 5, -rayon - 5, rayon + 5, rayon + 5), rayon_max=rayon)
    return coins, cote, H


def dessiner_analyse(image_path, H, coins, nom_sortie):
    """Image de contrôle : le carré trouvé reprojeté sur la photo."""
    img = cv2.imread(IMAGE_DEBUG if IMAGE_DEBUG else image_path)
    coins_px = cv2.perspectiveTransform(np.asarray(coins, np.float64).reshape(-1, 1, 2), np.linalg.inv(H))
    if derniere_feuille is not None:
        feuille_px = cv2.perspectiveTransform(derniere_feuille.reshape(-1, 1, 2), np.linalg.inv(H))
        cv2.polylines(img, [feuille_px.astype(np.int32)], True, (0, 200, 0), 3)
    cv2.polylines(img, [coins_px.astype(np.int32)], True, (0, 0, 255), 3)
    cv2.imwrite(nom_sortie, img)


# --- FONCTION PRINCIPALE (méthode du cercle, sans calibration) ---
def analyse_photo(image_path, diametre_reel):
    """
    Traite l'image, extrait la géométrie (cercle, feuille orange, carré inscrit)
    et affiche le graphique avec l'image RLE décodée dans le carré si elle est fournie.
    """
    img, gray, hsv, blur = load_and_preprocess(image_path)
    circle_px = detect_circle(blur)

    if circle_px is None:
        raise Exception ("Erreur : Aucun cercle détecté.")
    circle_px = np.uint16(np.around(circle_px))   # l'ancienne méthode travaille en pixels entiers

    # rect = detect_orange_rectangle(hsv, gray, circle_px)
    rect = detect_marked_rectangle(gray, circle_px)
    if rect is None:
        raise Exception ("Erreur : Feuille introuvable.")
        

    # Calculs géométriques
    rect_reels, center_real, size_real, angle_deg, rayon_reel = convert_to_real_coordinates(rect, circle_px, diametre_reel)
    verifier_taille_feuille(size_real)
    square_reels, square_side = get_largest_aligned_square_inside(center_real, size_real, angle_deg)

    
    if __name__ == "__main__":
        # Affichage des coordonnées dans la console
        print("\n==================================================")
        print(" COORD. DU CARRÉ INSCRI DANS LA FEUILLE (Origine = Centre)")
        print("==================================================")
        print(f"Taille du carré : {square_side:.2f} x {square_side:.2f}")
        for i, (x, y) in enumerate(square_reels, 1):
            print(f"Coin S{i} : X = {x:6.2f} | Y = {y:6.2f}")
        print("==================================================\n")

        # Affichage graphique avec l'image RLE plaquée dans le carré
        plot_geometry(
            rayon_reel, 
            rect_reels, 
            square_reels, 
            square_side
        )
    return square_reels

if __name__ == "__main__":
    # Essai sur une photo : python3 module/analyse_photo.py <photo.jpg>  -> écrit analyse_<photo>.jpg
    import sys
    photo = sys.argv[1] if len(sys.argv) > 1 else "photo_cercle.jpg"
    coins, cote, H = analyse_photo_feuille_cercle(photo, DIAMETRE_CERCLE)
    print(f"Carré de {cote:.1f} cm, coins (cm, repère du cercle) : {coins.round(1).tolist()}")
    dessiner_analyse(photo, H, coins, "analyse_" + os.path.basename(photo))
