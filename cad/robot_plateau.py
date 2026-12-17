"""
Robot dessinateur Start&Go — CoreXY sur un plateau en bois découpé au laser (version du 08/10).
Le plateau : 2 couches de contreplaqué de 5 mm collées, 840 x 840 mm, évidé au centre (640 x 640 mm)
pour se poser autour de la zone de 60 cm du règlement ; le carré découpé sert de plaque de dessin amovible.
Les pièces imprimées (socles des coins, moteurs, pieds du portique, supports des cartes) sont vissées
sur le bois avec des vis à bois (4 x 12), sans trou ni écrou dans le bois (19/10).
Toutes les cotes sont en mm, repère : origine au centre du plateau, sur la table.
X vers la droite, Y vers l'arrière (côté moteurs), Z vers le haut.
Chaque pièce est exportée à sa place dans le robot : si tu importes tous les
fichiers STEP dans le même Part Studio Onshape, le robot apparaît assemblé.

Pour modifier une cote : change le paramètre ci-dessous puis relance
    .venv-cad/bin/python robot_plateau.py
"""
import math, os
import cadquery as cq
V = cq.Vector

# ---------------------------------------------------------------- PARAMÈTRES
COURSE = 600          # course utile du stylo en X et en Y
# XL330 (fiche ROBOTIS : 20 x 34 x 26 mm, palonnier compris)  -> À VÉRIFIER
XL_L, XL_W, XL_H = 34.0, 20.0, 23.0   # corps sans palonnier (vérifié sur le modèle Moodle)
XL_HORN_D, XL_HORN_T = 16.0, 3.0      # palonnier : diamètre, épaisseur
XL_HORN_FROM_END = 9.5                # axe du palonnier / bout du boîtier (modèle Moodle)
XL_HORN_PCD = 12.0                    # 4 trous M2 sur un cercle de 12 mm (modèle Moodle)
XL_DOS = 3.0                          # palonnier libre au dos du moteur (Ø16, 3 mm) : logé dans un creux
JEU = 0.3                             # jeu d'impression pour les logements
# Guidage
TIGE_D = 8.0          # tiges lisses 8 mm
LM8_D, LM8_L = 15.0, 24.0   # roulements LM8UU
LM8_JEU = 0.4         # logement Ø 15,4 (21/10 : à 15,2 il fallait limer ; les trous horizontaux sortent plus petits)
PASSAGE_TIGE_D = 12.0 # passage de tige entre les 2 roulements (21/10 : 10,5 -> 12, la tige frottait)
GUIDAGE = "lm8uu"     # "lm8uu" : roulements linéaires LM8UU ; "lisse" : la tige glisse dans la pièce
TIGE_X_FLOTTANTE = 8.4   # 21/10 : côté droit, les tiges X coulissent dans le chariot Y (vis NON serrées) : sinon,
                         # le moindre défaut de parallélisme des tiges Y coince tout le portique
ALESAGE_LISSE = 8.25  # trou de glissement (8 mm + 0,25 de jeu ; à ajuster après un essai d'impression)
PORTEE = 12.0         # longueur de contact à chaque bout du palier lisse (le milieu est dégagé)
# Connecteurs XL330 (modèle Moodle) : 2 prises JST EH 3 broches DANS LE FOND du boîtier,
# entre 4 et 14 mm de l'axe du palonnier côté bout long ; on branche par-dessous et le câble
# ressort par les côtés. Le moteur repose donc sur 2 cales avec un vide dessous.
XL_PRISE_DE, XL_PRISE_A = 3.0, 16.0   # zone des prises (distance à l'axe, côté bout long, avec marge)
ESPACE_SOUS = 10.0    # vide sous le moteur pour les fiches et le pli des câbles
XL_COIN = (8.0, 22.5, 7.5)   # trous M2 traversants aux 4 coins du XL330 (modèle Moodle) : ±8 en largeur,
                              # à 22,5 mm de l'axe côté bout long et 7,5 mm côté palonnier
TROU_M2 = 2.4         # passage d'une vis M2
EP_DOS_BERCEAU = 4.0  # paroi arrière du berceau du moteur de levée (2 vis M2 la traversent)
# Tendeur : chaque moteur A/B est posé sur une glissière qui recule (vers +Y) sous l'action d'une vis M3
COURSE_TENSION = 5.0  # recul possible de la glissière (= 10 mm de courroie)
Z_TENSION = 40.0      # hauteur de la vis de tension
COLLIER_L = 5.5       # largeur du tunnel du collier (collier de 4,8 mm maxi)
MODULE = 1.0          # engrenage de levée du stylo (module 1, pignon 20 dents)
Z_PIGNON = 20
# Courroie GT2 6 mm, poulies 20 dents
R_PAS = 20 * 2 / (2 * math.pi)       # rayon primitif = 6.37
# Creux de la poulie motrice : profil GT2 2 mm de référence (Parametric Pulley, droftarts), 0,76 mm de profondeur.
# 21/10 : l'ancien creux (cylindre de Ø 1,2) ne faisait que 0,40 mm de profondeur, la courroie n'accrochait pas.
GT2_CREUX = [(0.747183, -0.5), (0.747183, 0), (0.647876, 0.037218), (0.598311, 0.130528), (0.578556, 0.238423),
             (0.547158, 0.343077), (0.504649, 0.443762), (0.451556, 0.53975), (0.358229, 0.636924), (0.2484, 0.707276),
             (0.127259, 0.750044), (0, 0.76447)]
GT2_CREUX = GT2_CREUX + [(-x, y) for x, y in reversed(GT2_CREUX)]
GT2_EP_LARGEUR = 0.2  # élargit chaque creux (compense le plastique qui déborde à l'impression)
GT2_EP_PROF = 0.15    # approfondit chaque creux (02/11 : la courroie sautait à 0,0)
POULIE_LARGEUR = 8.0  # hauteur de denture entre les 2 rebords (02/11 : 7,0, la courroie de 6 mm touchait les rebords)
POULIE_FOLLE_EP, POULIE_FOLLE_D = 8.5, 18.0   # poulie folle GT2 20 dents alésage 3 mm (achetée)
EPAULE_D, EPAULE_H = 5.5, 0.5   # 21/10 : les pièces ne touchent la poulie folle que sur sa bague intérieure (Ø 5,5),
                                # un appui Ø 8 frottait sur la bague extérieure et freinait la poulie
# Pinces de courroie du chariot stylo (21/10) : crans de 1 mm trop larges pour entrer entre les dents de la
# courroie (creux d'environ 0,85 mm) ; valeurs à confirmer avec eprouvette_pince
PINCE_FENTE = 1.7     # largeur de la fente
PINCE_CRAN = 0.6      # largeur d'un cran (pas de 2 mm, 0,75 de profondeur)
Z_COURROIE_BAS, Z_COURROIE_HAUT = 83.0, 95.0  # hauteur des 2 courroies
# Plateau en bois (découpe laser) : 2 couches de contreplaqué collées, cadre évidé au centre
EP_COUCHE = 5.0       # épaisseur d'une couche de contreplaqué (ancien plateau bois, DXF gardés dans decoupe_laser/)
# 21/10 : le bois a cassé ; nouveau plateau = UNE plaque de plastique d'environ 10 mm, découpée au laser en 2 pièces
EP_PLAQUE = 10.0      # épaisseur réelle de la plaque : À MESURER (tout ce qui est au-dessus suit automatiquement)
Z_BOIS = EP_PLAQUE    # dessus du plateau (le nom est resté « bois »)
TROU_PLAQUE = 3.3     # trous découpés dans la plaque : Ø 3,3 = perçage pour tarauder M4 (ou avant-trou de vis à bois)
BORD_TROU = 8.0       # distance minimale d'un trou au bord de la plaque ou au joint (le plastique fend près du bord)
QUEUE_X = 355.0       # queue d'aronde de chaque joint (|x|), sur les bandes latérales
QUEUE = (22.0, 32.0, 14.0)   # largeur au joint, largeur au bout, profondeur
CADRE = 840.0         # côté extérieur du plateau
OUVERTURE = 640.0     # côté du carré évidé au centre (la zone de 60 cm du règlement reste libre)
ENCOCHE_R = 15.0      # encoches en demi-cercle pour sortir la plaque centrale avec les doigts
TROU_M3 = 3.4         # trous de passage des vis M3 (dans les pièces imprimées)
# Fixation des pièces imprimées sur le bois (19/10) : vis à bois vissées directement, aucun trou ni écrou dans le bois
VIS_BOIS_TROU = 4.5   # passage dans le plastique : accepte les vis à bois de 3 à 4 mm (conseillée : 4 x 12 tête fraisée)
VIS_BOIS_TETE = 8.5   # fraisure à 90° (tête fraisée Ø 8 maxi ; une tête ronde se pose aussi dessus)
EP_SEMELLE = 4.0      # plastique sous la tête : une vis de 12 mm entre de 8 mm dans les 10 mm de bois sans le traverser
Z_SOCLE = 30.0        # dessus des socles imprimés (= hauteur de l'ancien cadre : tout ce qui est au-dessus est inchangé)
COIN = 50.0           # côté du bloc de coin
AXE_CADRE = 370.0     # axe des tiges Y (x = ±370) et des coins (y = ±370)
Z_TIGE = 48.0         # hauteur des tiges
STYLO_D = 11.0        # diamètre du stylo  (À ADAPTER à votre feutre)
# Portique de la caméra : 2 montants au milieu des côtés gauche et droit + 1 barre transversale.
# Tubes ou tourillons du commerce, même diamètre pour les 3 (À ADAPTER au matériau choisi).
TUBE_D = 8.0          # diamètre des montants (21/10 : tiges de 8 mm, comme la barre)
JEU_TUBE = 0.4        # jeu dans les manchons imprimés
X_MONTANT = 405.0     # axe des montants (|x|), à l'extérieur des chariots Y (qui s'arrêtent à 385)
H_BARRE = 450.0       # hauteur de l'axe de la barre (réglable au montage : les têtes coulissent)
# 21/10 : la barre du haut est une tige de 8 mm ; la Mega (+ shield) monte en haut avec la caméra (Vinmooog 110°),
# les 3 moteurs y sont reliés directement par des câbles d'environ 70 cm : barre vers 45 cm, pas plus haut
BARRE_D = 8.0         # diamètre de la barre du haut
# Caméra Vinmooog, objectif vers le bas, grand côté selon Y (le plus grand champ couvre l'avant-arrière et les repères)
# Cotes du plan de la fiche Amazon (image « Product size ») : tête 70 x 26 (bouts arrondis), 23 de profondeur
# objectif compris (l'objectif dépasse de 2,8) ; rotule + pince au milieu d'un grand côté, pince de 39 x 44 x 17
CAM_L = 70.0          # grand côté de la tête (objectif au milieu)
CAM_H = 26.0          # petit côté de la face avant
CAM_P = 20.2          # épaisseur de la tête, de la face avant au dos (sans l'objectif)
CAM_OBJ = 2.8         # saillie de l'objectif sous la face avant
JEU_CAM = 1.0

# Géométrie déduite
Y_TIGE_X = AXE_CADRE                 # tiges Y à x = ±370
YC_IN = 340.0                        # face intérieure du chariot Y (|x|)
YC_OUT = 385.0
YC_HALF = 42.0                       # demi-longueur du chariot Y (selon Y)
XROD_DY = 20.0                       # tiges X à y_g ± 20
IDL_X = 345.0                        # axe des poulies des chariots Y (|x|)
IDL_DY = -32.0                       # poulie folle du chariot Y, décalée vers l'avant
# CoreXY classique (corexy.com) : un moteur dans chaque coin arrière, la courroie y fait un demi-tour ;
# 2 poulies de renvoi dans chaque coin avant (une par courroie) ; 2 poulies empilées sur chaque chariot Y.
X_MOTEUR = IDL_X + 2 * R_PAS         # axe des moteurs (|x|) : 357,7 (brin intérieur aligné sur la poulie du chariot)
Y_MOTEUR = 381.0                     # axe des moteurs, derrière le bout des tiges Y
PROF_TIGE_ARR = 18.0                 # profondeur d'emboîtement des tiges Y dans les coins arrière (35 à l'avant)
Y_AV_A, Y_AV_B = -384.0, -356.0      # axes des poulies de renvoi avant : courroie haute A, courroie basse B
Z_PLATEAU = 36.0                     # dessus du plateau moteur (6 mm au-dessus du socle)
Z_ASSISE = Z_PLATEAU + ESPACE_SOUS   # dessous du XL330 (il repose sur 2 cales)
Z_PALONNIER = Z_ASSISE + XL_H + XL_HORN_T   # 72
# Surélévation de chaque moteur (19/10) : le moteur A (gauche, courroie haute) est monté de 12 mm sur des cales
# plus hautes, pour que sa courroie passe à 11 mm du palonnier comme celle de B (au lieu de 23 mm en porte-à-faux)
DZ_MOTEUR = {-1: Z_COURROIE_HAUT - Z_COURROIE_BAS, 1: 0.0}
X_PIGNON = 8.2 + 10.0                # axe du pignon (ligne primitive de la crémaillère à x = 8,2)
Y_FACE_MOTEUR = 3.5 + XL_HORN_T      # face avant du XL330 de levée (pignon de y = -2,5 à 3,5)
Z_PIGNON_AXE = Z_TIGE + 12 + 12.0    # axe du pignon : 12 mm au-dessus du chariot
Z_TOUR = Z_TIGE + 12 + 35            # haut de la tour de guidage

def B(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))
def C(p, d, r, h):
    return cq.Solid.makeCylinder(r, h, V(*p), V(*d))
def U(*s):
    out = s[0]
    for x in s[1:]: out = out.fuse(x)
    return out.clean()
def mirror_x(s): return s.mirror("YZ")

def palier(s, p0, d, longueur):
    """Perce le passage d'une tige mobile. p0 = début, d = direction unitaire.
    LM8UU : un logement de roulement à chaque bout (enfoncé jusqu'à l'épaulement), et entre les deux
    un simple passage de tige : les roulements ne peuvent pas glisser vers l'intérieur."""
    if GUIDAGE == "lm8uu":
        s = s.cut(C(p0, d, PASSAGE_TIGE_D/2, longueur))                         # passage de la tige (Ø 12)
        prof = LM8_L + 1.0                                                        # 0,5 hors pièce + 24 + 0,5 de marge
        p1 = tuple(p0[i] + d[i] * (longueur - prof) for i in range(3))
        for p in (p0, p1):
            s = s.cut(C(p, d, LM8_D/2 + LM8_JEU/2, prof))
        return s
    s = s.cut(C(p0, d, ALESAGE_LISSE/2, longueur))
    p1 = tuple(p0[i] + d[i] * (PORTEE + 1) for i in range(3))
    return s.cut(C(p1, d, TIGE_D/2 + 1.0, longueur - 2 * (PORTEE + 1)))

# ---------------------------------------------------------------- PLATEAU EN BOIS ET FIXATIONS
# Chaque pièce posée sur le bois a une semelle percée de passages de vis à bois. Le bois n'est pas percé
# à la découpe : les positions sont seulement gravées (petite croix) sur la couche du haut, et la vis
# (4 x 12) se visse directement dans les 2 couches collées, à la perceuse. Le dessous reste plat.
TROUS_BOIS = {}   # pièce -> [(x, y), ...] : positions des vis à bois
EMPREINTES = {}   # pièce -> (x0, x1, y0, y1) : contour gravé sur le cadre pour placer la pièce

def _dans_ouverture(x0, x1, y0, y1):
    o = OUVERTURE / 2
    return x0 < o and x1 > -o and y0 < o and y1 > -o

def trou_vis_bois(s, x, y):
    """Passage d'une vis à bois : trou lisse, fraisure à 90° dont le haut est à EP_SEMELLE au-dessus du bois,
    et lamage au-dessus si la pièce est plus épaisse (la tête est toujours à la même hauteur : une seule vis partout)."""
    r, R, z = VIS_BOIS_TROU / 2, VIS_BOIS_TETE / 2, Z_BOIS + EP_SEMELLE
    s = s.cut(C((x, y, Z_BOIS - 1), (0, 0, 1), r, EP_SEMELLE + 2))
    s = s.cut(cq.Solid.makeCone(r, R, R - r, V(x, y, z - (R - r)), V(0, 0, 1)))
    return s.cut(C((x, y, z - 0.01), (0, 0, 1), R, 3))

def semelle(nom, s, x0, x1, y0, y1, ep=EP_SEMELLE, marge=12.0):
    """Semelle de fixation sous la pièce s, débordant de `marge` autour de son empreinte (x0..x1, y0..y1),
    avec 4 passages de vis à bois dans les coins (hors de l'empreinte, donc accessibles par le dessus)."""
    lim = CADRE / 2 - 2
    a0, a1 = max(x0 - marge, -lim), min(x1 + marge, lim)
    b0, b1 = max(y0 - marge, -lim), min(y1 + marge, lim)
    assert not _dans_ouverture(a0, a1, b0, b1), f"{nom} déborde dans l'ouverture centrale"
    s = s.fuse(B(a0, a1, b0, b1, Z_BOIS, Z_BOIS + ep))
    trous = [(a0 + 6, b0 + 6), (a0 + 6, b1 - 6), (a1 - 6, b0 + 6), (a1 - 6, b1 - 6)]
    for x, y in trous:
        s = trou_vis_bois(s, x, y)
    TROUS_BOIS[nom] = trous
    EMPREINTES[nom] = (a0, a1, b0, b1)
    return s

X_IN_ARR = X_MOTEUR - (XL_L - XL_HORN_FROM_END) - 3 - JEU   # bord intérieur des coins arrière (|x|)
G_Y0 = Y_MOTEUR - XL_W/2 - JEU/2 - 3 - 0.85                    # avant de la glissière (1 mm derrière la tour)
G_Y1 = 401.0                                                    # arrière de la glissière (position de départ)
Y_PATTE = G_Y1 + COURSE_TENSION + 0.5                           # patte fixe qui reçoit la vis de tension

def vis_glissiere(sx):
    """Les 2 vis M3 de blocage de la glissière, vissées dans le socle (position fixe), côté extérieur."""
    return [(sx * 383.0, 375.0), (sx * 383.0, 393.0)]

def support(nom, sx, sy, arriere):
    """Socle imprimé d'un coin, vissé sur le bois en (sx*370, sy*370). Au-dessus du socle (z > 30),
    la géométrie est celle des anciens coins : tour porte-tige Y, et
    - à l'arrière : le socle reçoit la glissière du moteur (pièce séparée) et une patte pour la vis de tension ;
    - à l'avant : 2 piliers portant chacun une poulie de renvoi (une par courroie)."""
    cx, cy = sx * AXE_CADRE, sy * AXE_CADRE
    h = COIN / 2
    fy = cy - sy * h                         # face tournée vers le centre
    x_in = X_IN_ARR if arriere else 335.0
    x0, x1 = sorted((sx * x_in, sx * (AXE_CADRE + h)))
    y0, y1 = cy - h, cy + h
    if arriere:
        y1 = Y_PATTE + 0.01                  # socle prolongé vers l'arrière sous la glissière, jusqu'à la patte
    s = B(x0, x1, y0, y1, Z_BOIS, Z_SOCLE)
    tx = sx * Y_TIGE_X
    prof = PROF_TIGE_ARR if arriere else 35
    if arriere:   # tour courte : le moteur est juste derrière le bout de la tige
        s = s.fuse(B(tx - 12, tx + 12, *sorted((fy, fy + sy * (prof + 3))), Z_SOCLE - 0.01, Z_TIGE + 9))
        xv = sx * (X_MOTEUR + 5)             # axe de la vis de tension
        s = s.fuse(B(xv - 8, xv + 8, Y_PATTE, Y_PATTE + 5, Z_BOIS, Z_TENSION + 6))
        s = s.cut(C((xv, Y_PATTE + 6, Z_TENSION), (0, -1, 0), TROU_M3 / 2, 7))
        for px, py in vis_glissiere(sx):     # avant-trous des vis de blocage (M3 auto-taraudeuses)
            s = s.cut(C((px, py, Z_SOCLE - 14), (0, 0, 1), 1.25, 15))
        y1 = Y_PATTE + 5
    else:
        s = s.fuse(B(tx - 12, tx + 12, y0, y1, Z_SOCLE - 0.01, Z_TIGE + 9))
        for xp, yp, zc in renvois_avant(sx):
            s = pilier(s, xp, yp, Z_SOCLE, zc)
    s = s.cut(C((tx, fy, Z_TIGE), (0, sy, 0), TIGE_D / 2 + 0.1, prof))
    s = s.cut(C((tx, fy + sy * prof / 2, Z_TIGE), (0, 0, 1), 1.4, 20))   # vis M3 de serrage (auto-taraudeuse)
    s = semelle(nom, s, x0, x1, y0, y1)
    return s.clean()


def renvois_avant(sx):
    """Les 2 poulies de renvoi d'un coin avant : [(x, y, hauteur de courroie), ...].
    Courroie A (haute) : extérieure à gauche, intérieure à droite. Courroie B (basse) : l'inverse.
    Vues de dessus, les 2 courroies se croisent devant le chariot Y droit, à 2 hauteurs différentes."""
    xA = -X_MOTEUR if sx < 0 else IDL_X
    xB = -IDL_X if sx < 0 else X_MOTEUR
    return [(xA, Y_AV_A, Z_COURROIE_HAUT), (xB, Y_AV_B, Z_COURROIE_BAS)]

def pilier(s, ax, ay, z0, z_courroie):
    """Pilier sous une poulie folle achetée : la poulie est vissée par le dessus (vis M3x20
    auto-taraudeuse dans le pilier). Le pilier est sous la poulie : les courroies passent au-dessus."""
    z_haut = z_courroie - POULIE_FOLLE_EP/2 - 1.0          # 1 mm : rondelle sous la poulie
    p = B(ax - 8, ax + 8, ay - 9, ay + 9, z0 - 0.01, z_haut - 3)
    p = p.fuse(C((ax, ay, z_haut - 3.01), (0, 0, 1), 4.0, 3.01))
    s = s.fuse(p)
    return s.cut(C((ax, ay, z_haut - 15), (0, 0, 1), 1.25, 16))   # avant-trou M3

def poste(s, sx, sty):
    """Logement d'un XL330 couché, palonnier vers le haut, axe en (sx*X_MOTEUR, sty).
    Le moteur repose sur 2 cales (côté palonnier et bout long). Entre les deux, sous les prises
    JST, un vide de ESPACE_SOUS mm ouvert des deux côtés : on branche par-dessous, le câble
    ressort sur le côté."""
    ax = sx * X_MOTEUR
    za = Z_ASSISE + DZ_MOTEUR[sx]          # dessous du moteur (cales plus hautes pour le moteur A)
    x_ext = ax + sx * XL_HORN_FROM_END
    x_int = ax - sx * (XL_L - XL_HORN_FROM_END)
    x0, x1 = sorted((x_ext, x_int))
    w = XL_W/2 + JEU/2; l0, l1 = x0 - JEU/2, x1 + JEU/2
    murs = B(l0 - 3, l1 + 3, sty - w - 3, sty + w + 3, Z_PLATEAU - 0.01, za + 18)
    s = s.fuse(murs).cut(B(l0, l1, sty - w, sty + w, Z_PLATEAU, za + 30))
    # cales : côté palonnier (avec creux pour le palonnier libre du dos) et côté bout long
    c0, c1 = sorted((x_ext + sx * JEU/2, ax - sx * XL_PRISE_DE))
    cale = B(c0, c1, sty - w, sty + w, Z_PLATEAU - 0.01, za)
    cale = cale.cut(C((ax, sty, za - XL_DOS - 0.5), (0, 0, 1), XL_HORN_D/2 + 0.6, XL_DOS + 1))
    c0, c1 = sorted((ax - sx * XL_PRISE_A, x_int - sx * JEU/2))
    cale = cale.fuse(B(c0, c1, sty - w, sty + w, Z_PLATEAU - 0.01, za))
    s = s.fuse(cale)
    # passage des câbles : fenêtres dans les deux murs latéraux, en face des prises
    f0, f1 = sorted((ax - sx * XL_PRISE_DE, ax - sx * XL_PRISE_A))
    s = s.cut(B(f0, f1, sty - w - 4, sty + w + 4, Z_PLATEAU, za + 6))
    # tunnel du collier de serrage sous le bout long du moteur : le collier passe sous le moteur,
    # remonte le long des 2 murs et serre le dessus du moteur (zone libre, loin du palonnier)
    t0, t1 = sorted((ax - sx * 17.5, ax - sx * (17.5 + COLLIER_L)))
    s = s.cut(B(t0, t1, sty - w - 4, sty + w + 4, Z_PLATEAU + 2, Z_PLATEAU + 5))
    return s

def glissiere_moteur(sx):
    """Glissière d'un moteur A/B (pièce séparée posée sur le socle arrière) : plateau, logement du XL330,
    bloc arrière avec écrou M3 prisonnier. La vis de tension traverse la patte fixe du socle et tire
    la glissière vers l'arrière (+Y) : la courroie se tend. 2 vis M3 dans des trous oblongs la bloquent."""
    ax, sty = sx * X_MOTEUR, Y_MOTEUR
    x0, x1 = sorted((sx * X_IN_ARR, sx * (AXE_CADRE + COIN / 2)))
    s = B(x0, x1, G_Y0, G_Y1, Z_SOCLE, Z_PLATEAU)
    s = poste(s, sx, sty)
    xv = sx * (X_MOTEUR + 5)
    yr = sty + XL_W/2 + JEU/2 + 3                                         # face arrière des murs
    s = s.fuse(B(xv - 8, xv + 8, yr - 0.01, G_Y1, Z_PLATEAU - 0.01, Z_TENSION + 6))
    s = s.cut(B(xv - 2.9, xv + 2.9, G_Y1 - 4.5, G_Y1 - 1.9, Z_TENSION - 3.25, Z_TENSION + 7))   # écrou M3, par le dessus
    s = s.cut(C((xv, G_Y1 + 1, Z_TENSION), (0, -1, 0), TROU_M3 / 2, G_Y1 + 1 - (sty + 3)))
    for px, py in vis_glissiere(sx):        # oblongs : la glissière recule, la vis reste en place
        for yy in (py, py - COURSE_TENSION):
            s = s.cut(C((px, yy, Z_SOCLE - 1), (0, 0, 1), TROU_M3 / 2, 8))
        s = s.cut(B(px - TROU_M3 / 2, px + TROU_M3 / 2, py - COURSE_TENSION, py, Z_SOCLE - 1, Z_PLATEAU + 1))
    return s.clean()

# ---------------------------------------------------------------- POULIE MOTRICE
def _trous_palonnier(s, ax, ay, z0, r=1.1, h=6):
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        s = s.cut(C((ax + XL_HORN_PCD/2 * math.cos(a), ay + XL_HORN_PCD/2 * math.sin(a), z0), (0, 0, 1), r, h))
    return s

def _trous_m3(s, ax, ay, z0, r, h):
    for i in range(3):
        a = math.pi / 6 + i * 2 * math.pi / 3
        s = s.cut(C((ax + 11 * math.cos(a), ay + 11 * math.sin(a), z0), (0, 0, 1), r, h))
    return s

def adaptateur_palonnier(sx, sty):
    """Disque vissé sur le palonnier XL330 (4 vis M2x6 par le dessus),
    avec 3 écrous M3 prisonniers dessous pour fixer la poulie."""
    ax, ay, z0 = sx * X_MOTEUR, sty, Z_PALONNIER + DZ_MOTEUR[sx]
    s = C((ax, ay, z0), (0, 0, 1), 15.0, 3)
    s = _trous_palonnier(s, ax, ay, z0 - 1)
    s = s.cut(C((ax, ay, z0 - 1), (0, 0, 1), 2.0, 5))
    s = _trous_m3(s, ax, ay, z0 - 1, 1.65, 5)
    for i in range(3):                                   # écrous M3 prisonniers
        a = math.pi / 6 + i * 2 * math.pi / 3
        cx, cy = ax + 11 * math.cos(a), ay + 11 * math.sin(a)
        hexa = cq.Wire.makePolygon([V(cx + 3.25*math.cos(k*math.pi/3), cy + 3.25*math.sin(k*math.pi/3), z0 - 0.01) for k in range(7)])
        s = s.cut(cq.Solid.extrudeLinear(hexa, [], V(0, 0, 2.5)))
    return s.clean()

def poulie_motrice(sx, sty, z_courroie):
    """Poulie GT2 20 dents imprimée, vissée sur l'adaptateur par 3 vis M3 (têtes accessibles).
    Fût fin (Ø9) pour laisser passer l'autre courroie à côté."""
    ax, ay = sx * X_MOTEUR, sty
    z0 = Z_PALONNIER + DZ_MOTEUR[sx] + 3
    r_ext = R_PAS - 0.254
    s = C((ax, ay, z0), (0, 0, 1), 15.0, 3)
    z_dents = z_courroie - POULIE_LARGEUR / 2
    s = s.fuse(C((ax, ay, z0 + 3 - 0.01), (0, 0, 1), 4.5, z_dents - 1 - (z0 + 3) + 0.02))
    s = s.fuse(C((ax, ay, z_dents - 1), (0, 0, 1), 7.5, 1))
    dents = C((ax, ay, z_dents - 0.01), (0, 0, 1), r_ext, POULIE_LARGEUR + 0.02)
    kl = (1.494 + GT2_EP_LARGEUR) / 1.494; kp = (0.764 + GT2_EP_PROF) / 0.764
    dist = math.sqrt(r_ext**2 - (1.494 + GT2_EP_LARGEUR)**2 / 4)   # le bord du creux tombe sur le diamètre extérieur
    for i in range(20):
        a = 2 * math.pi * i / 20
        ux, uy, tx, ty = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
        pts = [V(ax + ux * (dist - py * kp) + tx * px * kl, ay + uy * (dist - py * kp) + ty * px * kl, z_dents - 1) for px, py in GT2_CREUX]
        creux = cq.Solid.extrudeLinear(cq.Wire.makePolygon(pts + [pts[0]]), [], V(0, 0, POULIE_LARGEUR + 2))
        dents = dents.cut(creux)
    s = s.fuse(dents).fuse(C((ax, ay, z_dents + POULIE_LARGEUR), (0, 0, 1), 7.5, 1)).clean()
    s = _trous_m3(s, ax, ay, z0 - 1, 1.7, 5)
    s = _trous_palonnier(s, ax, ay, z0 - 0.01, r=2.3, h=2.0)     # logements des têtes M2
    s = s.cut(C((ax, ay, z0 - 1), (0, 0, 1), 2.0, 60))
    return s

# ---------------------------------------------------------------- CHARIOT Y
def chariot_y(sx, yg=0.0):
    """Chariot sur la tige Y : 2 LM8UU, porte les 2 tiges X et 2 poulies folles empilées."""
    x0, x1 = sorted((sx * YC_IN, sx * YC_OUT))
    zb, zt = Z_TIGE - 11.5, Z_TIGE + 12
    s = B(x0, x1, yg - YC_HALF, yg + YC_HALF, zb, zt)
    s = palier(s, (sx * Y_TIGE_X, yg - YC_HALF - 0.5, Z_TIGE), (0, 1, 0), 2*YC_HALF + 1)
    # emboîtement des tiges X (15 mm de profondeur) + vis de serrage M3
    r_tige = TIGE_X_FLOTTANTE / 2 if sx > 0 else TIGE_D/2 + 0.1
    for dy in (-XROD_DY, XROD_DY):
        s = s.cut(C((sx * (YC_IN - 1), yg + dy, Z_TIGE), (sx, 0, 0), r_tige, 16))
        s = s.cut(C((sx * (YC_IN + 8), yg + dy, Z_TIGE), (0, 0, 1), 1.4, 20))
    # poulies folles : fût jusqu'au bas de la poulie basse, vis M3 traversante, écrou dessous
    ax, ay = sx * IDL_X, yg + IDL_DY
    z_poulie = Z_COURROIE_BAS - POULIE_FOLLE_EP/2
    s = s.fuse(C((ax, ay, zt - 0.01), (0, 0, 1), 4.0, z_poulie - EPAULE_H - zt + 0.01))
    s = s.fuse(C((ax, ay, z_poulie - EPAULE_H - 0.01), (0, 0, 1), EPAULE_D / 2, EPAULE_H + 0.01))   # appui sur la bague intérieure
    s = s.cut(C((ax, ay, zb - 1), (0, 0, 1), 1.65, 60))
    s = s.cut(cq.Solid.extrudeLinear(cq.Wire.makePolygon([V(ax + 3.2*math.cos(a*math.pi/3), ay + 3.2*math.sin(a*math.pi/3), zb - 0.1) for a in range(7)]), [], V(0, 0, 3.1)))
    return s.clean()

def entretoise():
    """Entretoise entre les 2 poulies folles empilées."""
    h = (Z_COURROIE_HAUT - POULIE_FOLLE_EP/2) - (Z_COURROIE_BAS + POULIE_FOLLE_EP/2)
    s = U(C((0, 0, 0), (0, 0, 1), EPAULE_D / 2, h), C((0, 0, EPAULE_H), (0, 0, 1), 4.0, h - 2 * EPAULE_H))   # appuis Ø 5,5 aux 2 bouts
    return s.cut(C((0, 0, -1), (0, 0, 1), 1.65, h + 2))

# ---------------------------------------------------------------- CHARIOT STYLO
def chariot_stylo(xc=0.0, yg=0.0):
    """Chariot central : 2x2 LM8UU sur les tiges X, trou vertical pour le stylo,
    2 pinces de courroie de chaque côté, logement du 3e XL330 (levée du stylo)."""
    hx = 30.0
    zb, zt = Z_TIGE - 11.5, Z_TIGE + 12
    s = B(xc - hx, xc + hx, yg - XROD_DY - 11.5, yg + XROD_DY + 11.5, zb, zt)
    for dy in (-XROD_DY, XROD_DY):
        s = palier(s, (xc - hx - 0.5, yg + dy, Z_TIGE), (1, 0, 0), 2*hx + 1)
    # couloir vertical du porte-stylo (+ fente de la crémaillère côté +X)
    s = s.cut(B(xc - 8.3, xc + 7.3, yg - 8.3, yg + 8.3, zb - 1, 200))
    s = s.cut(B(xc + 7.0, xc + 9.8, yg - 3.4, yg + 4.2, zb - 1, 200))
    # pinces de courroie : une tour de chaque côté, 2 fentes (courroie basse et haute).
    # Sur la barre, chaque brin longe sa poulie folle du côté où il tourne : à gauche la courroie
    # haute passe devant la poulie (y = IDL_DY - R) et la basse derrière ; à droite c'est l'inverse.
    # Les dents de la courroie sont toutes tournées vers l'avant (-Y) : crans de ce côté.
    ylo, yhi = yg + IDL_DY - R_PAS - 6, yg + IDL_DY + R_PAS + 6
    for sx in (-1, 1):
        t0, t1 = sorted((xc + sx * 22, xc + sx * hx))
        tour = B(t0, t1, ylo, yhi, zt - 0.01, Z_COURROIE_HAUT + 6)
        tour = tour.fuse(B(t0, t1, ylo, yg - XROD_DY - 11.5 + 0.01, zb, zt))
        for zc, by in ((Z_COURROIE_HAUT, yg + IDL_DY + sx * R_PAS), (Z_COURROIE_BAS, yg + IDL_DY - sx * R_PAS)):
            fente = B(t0 - 1, t1 + 1, by - PINCE_FENTE / 2, by + PINCE_FENTE / 2, zc - 3.3, zc + 3.3)
            for k in range(5):                             # crans au pas de 2 mm
                xk = t0 + 0.5 + 2 * k
                fente = fente.cut(B(xk, xk + PINCE_CRAN, by - PINCE_FENTE / 2, by - PINCE_FENTE / 2 + 0.75, zc - 4, zc + 4))
            tour = tour.cut(fente)
        s = s.fuse(tour)
    # tour de guidage du porte-stylo (3 faces, ouverte côté pignon), fente d'accès à la vis
    tour = U(B(xc - 11.3, xc - 8.3, yg - 11.3, yg + 11.3, zt - 0.01, Z_TOUR),
             B(xc - 11.3, xc + 7.3, yg - 11.3, yg - 8.3, zt - 0.01, Z_TOUR),
             B(xc - 11.3, xc + 7.3, yg + 8.3, yg + 11.3, zt - 0.01, Z_TOUR))
    tour = tour.cut(B(xc - 12, xc - 8, yg - 3, yg + 3, zt + 4, Z_TOUR - 4))
    s = s.fuse(tour)
    # berceau du XL330 de levée : debout, palonnier vers -Y, axe horizontal en (X_PIGNON, Z_PIGNON_AXE)
    mx0, mx1 = xc + X_PIGNON - XL_W/2 - JEU/2, xc + X_PIGNON + XL_W/2 + JEU/2
    my0, my1 = yg + Y_FACE_MOTEUR, yg + Y_FACE_MOTEUR + XL_H + JEU
    zb_m = Z_PIGNON_AXE - XL_HORN_FROM_END
    ep = EP_DOS_BERCEAU
    berceau = B(mx0 - 2.5, mx1 + 2.5, my0, my1 + ep, zt - 0.01, zb_m + 18)
    berceau = berceau.cut(B(mx0, mx1, my0 - 1, my1, zb_m, zb_m + 40))
    berceau = berceau.cut(C((xc + X_PIGNON, my1 - 1, Z_PIGNON_AXE), (0, 1, 0), XL_HORN_D/2 + 0.6, ep + 2))   # palonnier arrière
    # prises JST dans le fond du moteur (face +Y), au-dessus de l'axe : fenêtre pour brancher par l'arrière
    berceau = berceau.cut(B(mx0 - 3, mx1 + 3, my1 - 8, my1 + ep + 1, Z_PIGNON_AXE + XL_PRISE_DE, zb_m + 40))
    # 2 vis M2 x 12 par l'arrière, dans les 2 trous de coin du moteur côté palonnier : sans elles, la réaction
    # du stylo sur la feuille pousse le pignon vers le haut et sort le moteur de son berceau
    for dx in (-XL_COIN[0], XL_COIN[0]):
        berceau = berceau.cut(C((xc + X_PIGNON + dx, my1 - 0.5, Z_PIGNON_AXE - XL_COIN[2]), (0, 1, 0), TROU_M2 / 2, ep + 1))
    s = s.fuse(berceau)
    s = s.cut(B(xc - 8.3, xc + 7.3, yg - 8.3, yg + 8.3, zb - 1, 200))      # le berceau ne doit pas empiéter sur le couloir
    s = s.cut(B(xc + 7.0, xc + 9.8, yg - 3.4, yg + 4.2, zb - 1, 200))
    return s.clean()

def _developpante(z, m):
    """Profil 2D d'un pignon à développante (angle de pression 20°), centré en 0."""
    r = z * m / 2; rb = r * math.cos(math.radians(20)); ra = r + m; rf = r - 1.25 * m
    inv = lambda a: math.tan(a) - a
    a0 = math.radians(20)
    def demi(rho):
        rho = max(rho, rb)
        return math.pi / (2 * z) + inv(a0) - inv(math.acos(rb / rho))
    pts = []
    rhos = [rf] + [max(rb, rf) + (ra - max(rb, rf)) * k / 6 for k in range(7)]
    for k in range(z):
        c = 2 * math.pi * k / z
        g = [(rho, c - demi(rho)) for rho in rhos]
        d = [(rho, c + demi(rho)) for rho in reversed(rhos)]
        for rho, a in g + d:
            pts.append((rho * math.cos(a), rho * math.sin(a)))
        cn = 2 * math.pi * (k + 1) / z
        a1, a2 = c + demi(rf), cn - demi(rf)
        for t in (1/3, 2/3):
            aa = a1 + (a2 - a1) * t
            pts.append((rf * math.cos(aa), rf * math.sin(aa)))
    return pts

def pignon_stylo(xc=0.0, yg=0.0):
    """Pignon 20 dents module 1, vissé sur le palonnier du XL330 de levée (4 vis M2x6 lamées)."""
    pts = _developpante(Z_PIGNON, MODULE)
    ep = 6.0
    fil = cq.Wire.makePolygon([V(x, y, 0) for x, y in pts] + [V(*pts[0], 0)])
    g = cq.Solid.extrudeLinear(fil, [], V(0, 0, ep))
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        px, py = XL_HORN_PCD/2 * math.cos(a), XL_HORN_PCD/2 * math.sin(a)
        g = g.cut(C((px, py, -1), (0, 0, 1), 1.1, ep + 2))
        g = g.cut(C((px, py, -1), (0, 0, 1), 2.2, 1 + ep - 3))     # lamage : il reste 3 mm sous la tête
    g = g.cut(C((0, 0, -1), (0, 0, 1), 2.0, ep + 2))
    # plan XY -> plan XZ, face vissée côté +Y contre le palonnier
    g = g.rotate(V(0, 0, 0), V(1, 0, 0), -90)                        # extrusion vers +Y
    return g.translate(V(xc + X_PIGNON, yg + Y_FACE_MOTEUR - XL_HORN_T - ep, Z_PIGNON_AXE)).clean()

def porte_stylo(xc=0.0, yg=0.0, z0=None):
    """Coulisseau vertical qui tient le stylo (vis M3), avec une crémaillère sur la face +X.
    Imprimer couché sur une face latérale (±Y) pour que les dents soient nettes."""
    z_ref = Z_TIGE - 11.5 + 2
    if z0 is None: z0 = z_ref
    L = 55.0
    s = B(xc - 8, xc + 7, yg - 8, yg + 8, z0, z0 + L)
    s = s.cut(C((xc, yg, z0 - 1), (0, 0, 1), STYLO_D/2 + 0.2, L + 2))
    s = s.cut(C((xc - 9, yg, z0 + L - 15), (1, 0, 0), 1.4, 6))           # vis M3 de serrage du stylo
    # crémaillère module 1 : ligne primitive à x = xc + X_PIGNON - rayon primitif
    xp = xc + X_PIGNON - Z_PIGNON * MODULE / 2
    pas = math.pi * MODULE; t = math.tan(math.radians(20))
    prof = []
    n = int(L / pas) + 1
    o = (Z_PIGNON_AXE - z_ref - pas / 2) % pas        # un creux face au pignon en position de référence
    for k in range(n):
        zc = z0 + o + k * pas
        h_pied, h_tete = xp - 1.25 * MODULE, xp + MODULE
        e_pied = pas / 4 + 1.25 * MODULE * t; e_tete = pas / 4 - MODULE * t
        prof += [(h_pied, zc - pas/2 + 0.001), (h_pied, zc - e_pied), (h_tete, zc - e_tete), (h_tete, zc + e_tete), (h_pied, zc + e_pied)]
    prof = [(x, z) for x, z in prof if z0 <= z <= z0 + L]
    prof = [(xc + 6.9, z0)] + [(h_pied if False else prof[0][0], z0)] + prof + [(prof[-1][0], z0 + L), (xc + 6.9, z0 + L)]
    fil = cq.Wire.makePolygon([V(x, yg - 2.5, z) for x, z in prof] + [V(prof[0][0], yg - 2.5, prof[0][1])])
    cr = cq.Solid.extrudeLinear(fil, [], V(0, 6.0, 0))
    return s.fuse(cr).clean()

# ---------------------------------------------------------------- PORTIQUE CAMÉRA
def pied_portique(nom, sx):
    """Pied d'un montant de portique, vissé sur la bande latérale du cadre (4 vis M3) :
    semelle, manchon vertical (fond à 4 mm), nervure avant-arrière, vis de blocage M3."""
    ax = sx * X_MONTANT
    r_int = TUBE_D / 2 + JEU_TUBE / 2; r_ext = r_int + 4
    x0, x1 = sorted((sx * 390.0, sx * (CADRE / 2 - 2)))
    s = B(x0, x1, -75, 75, Z_BOIS, Z_BOIS + 6)
    nerv = cq.Wire.makePolygon([V(ax - 3, -75, Z_BOIS), V(ax - 3, 75, Z_BOIS), V(ax - 3, 12, Z_BOIS + 70),
                                V(ax - 3, -12, Z_BOIS + 70), V(ax - 3, -75, Z_BOIS)])
    s = s.fuse(cq.Solid.extrudeLinear(nerv, [], V(6, 0, 0)))
    s = s.fuse(C((ax, 0, Z_BOIS), (0, 0, 1), r_ext, 70))
    s = s.cut(C((ax, 0, Z_BOIS + 4), (0, 0, 1), r_int, 70))
    s = s.cut(C((sx * (X_MONTANT + r_ext + 1), 0, Z_BOIS + 45), (-sx, 0, 0), 1.4, 6))   # vis de blocage M3
    trous = [(sx * 397, -60), (sx * 397, 60), (sx * 411, -60), (sx * 411, 60)]
    for x, y in trous:       # semelle de 6 mm : lamage de 2 mm, la tête est à 4 mm du bois comme partout
        s = trou_vis_bois(s, x, y)
    TROUS_BOIS[nom] = trous
    EMPREINTES[nom] = (x0, x1, -75, 75)
    return s.clean()

# ---------------------------------------------------------------- ÉLECTRONIQUE (bande arrière)
# Trous de fixation des cartes (mm, depuis le coin bas gauche de la carte, connecteurs USB à gauche)
MEGA = (101.6, 53.3, [(13.97, 2.54), (15.24, 50.8), (66.04, 7.62), (66.04, 35.56), (90.17, 50.8), (96.52, 2.54)], 1.25)
PI = (85.0, 56.0, [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)], 1.05)
POS_MEGA = (-165.0, 352.0)      # coin bas gauche de l'Arduino Mega (+ shield Dynamixel empilé)
POS_PI = (45.0, 350.0)          # coin bas gauche de la Raspberry Pi
# Cartes tournées de 180° : la prise USB de la Mega (à droite) fait face aux ports USB de la Pi (à gauche),
# un câble USB court suffit ; l'alimentation USB-C et le HDMI de la Pi sortent par l'arrière du plateau.
TOURNE_MEGA, TOURNE_PI = True, True
H_ENTRETOISE = 6.0

def support_carte(nom, pos, carte, tourne=False):
    """Plateau imprimé vissé sur le bois (4 vis à bois), avec des plots de 6 mm où la carte se visse
    (vis auto-taraudeuses M3 pour la Mega, M2,5 pour la Pi). tourne = carte tournée de 180°."""
    L, W, trous_carte, r_vis = carte
    if tourne:
        trous_carte = [(L - hx, W - hy) for hx, hy in trous_carte]
    x0, y0 = pos
    m = 10.0
    s = B(x0 - m, x0 + L + m, y0 - 3, y0 + W + 3, Z_BOIS, Z_BOIS + EP_SEMELLE)
    for hx, hy in trous_carte:
        s = s.fuse(C((x0 + hx, y0 + hy, Z_BOIS + EP_SEMELLE - 0.01), (0, 0, 1), 3.0, H_ENTRETOISE))
        s = s.cut(C((x0 + hx, y0 + hy, Z_BOIS + 1), (0, 0, 1), r_vis, EP_SEMELLE + H_ENTRETOISE))
    trous = [(x0 - m / 2, y0 + 6), (x0 - m / 2, y0 + W - 6), (x0 + L + m / 2, y0 + 6), (x0 + L + m / 2, y0 + W - 6)]
    for x, y in trous:
        s = trou_vis_bois(s, x, y)
    TROUS_BOIS[nom] = trous
    EMPREINTES[nom] = (x0 - m, x0 + L + m, y0 - 3, y0 + W + 3)
    return s.clean()

def serre_cable(nom, x=0.0, y=400.0):
    """Arceau qui tient le câble de l'alimentation 5 V à l'arrière (câble Ø 6 mm maxi)."""
    s = B(x - 20, x + 20, y - 8, y + 8, Z_BOIS, Z_BOIS + EP_SEMELLE)
    s = s.fuse(B(x - 7, x + 7, y - 8, y + 8, Z_BOIS, Z_BOIS + 11))
    s = s.cut(C((x, y - 9, Z_BOIS + 3.5), (0, 1, 0), 3.4, 18))
    trous = [(x - 15, y), (x + 15, y)]
    for px, py in trous:
        s = trou_vis_bois(s, px, py)
    TROUS_BOIS[nom] = trous
    EMPREINTES[nom] = (x - 20, x + 20, y - 8, y + 8)
    return s.clean()


def eprouvette():
    """Pièce d'essai à imprimer AVANT le reste (mêmes réglages, couchée comme les chariots) :
    3 logements de LM8UU (Ø 15,0 / 15,2 / 15,4) et 3 passages de tige (Ø 8,0 / 8,2 / 8,4), trous horizontaux.
    Repères sur le dessus : 1, 2 ou 3 encoches = petit, moyen, grand. Garder le diamètre où le roulement
    entre en force à la main, et où la tige coulisse sans jeu ; reporter dans LM8_JEU et dans le perçage des tiges."""
    s = B(0, 84, 0, 26, 0, 22)
    for i, d in enumerate((15.0, 15.2, 15.4)):
        x = 12 + 15 * i
        s = s.cut(C((x, -1, 11), (0, 1, 0), d / 2, 28))
        for k in range(i + 1):
            s = s.cut(B(x - 3 + 2.2 * k, x - 2 + 2.2 * k, 3, 23, 21, 23))
    for i, d in enumerate((8.0, 8.2, 8.4)):
        x = 57 + 10 * i
        s = s.cut(C((x, -1, 11), (0, 1, 0), d / 2, 28))
        for k in range(i + 1):
            s = s.cut(B(x - 2.5 + 2 * k, x - 1.5 + 2 * k, 3, 23, 21, 23))
    return s.clean()


def tete_portique(sx, z=None):
    """Tête de montant : manchon vertical traversant (coulisse sur le montant, bloqué par une vis M3
    à la hauteur voulue) + manchon horizontal qui reçoit la barre transversale."""
    if z is None: z = H_BARRE
    ax = sx * X_MONTANT
    r_int = TUBE_D/2 + JEU_TUBE/2; r_ext = r_int + 4
    rb = BARRE_D/2 + JEU_TUBE/2; rb_ext = rb + 4                                         # manchon de la barre
    s = C((ax, 0, z - 25), (0, 0, 1), r_ext, 50)
    s = s.fuse(C((ax - sx * (r_int + 0.5), 0, z), (-sx, 0, 0), rb_ext, 40))
    s = s.cut(C((ax, 0, z - 26), (0, 0, 1), r_int, 52))
    s = s.cut(C((ax - sx * (r_int + 0.01), 0, z), (-sx, 0, 0), rb, 42))                 # fond du manchon = paroi du vertical
    s = s.cut(C((ax + sx * (r_ext + 1), 0, z - 17), (-sx, 0, 0), 1.4, 6))               # blocage sur le montant
    s = s.cut(C((ax - sx * (r_int + 25), 0, z + rb_ext + 1), (0, 0, -1), 1.4, 6))       # blocage de la barre
    return s.clean()

def longueur_barre():
    return 2 * (X_MONTANT - TUBE_D/2 - JEU_TUBE/2) - 2

# Support du haut, au milieu de la barre : 2 demi-coquilles serrées sur la barre par 4 vis M3 x 20.
# Dessus : plateau de la Mega (+ shield). Dessous : berceau de la caméra, objectif vers le bas.
# La rotule et la pince de la caméra sortent d'un grand côté (côté +X) : ce côté du berceau reste ouvert.
CAM_XI = CAM_H / 2 + JEU_CAM / 2      # demi-largeur intérieure du berceau selon X
CAM_YI = CAM_L / 2 + JEU_CAM / 2      # demi-longueur intérieure selon Y
SH_X0, SH_X1 = -(CAM_XI + 3), 30.0    # étendue des coquilles selon la barre (la pince est entre CAM_XI et SH_X1)
SH_Y = 15.0                           # demi-largeur des coquilles
SH_JOINT = 0.25                       # demi-jeu entre les 2 coquilles : elles serrent la barre quand on visse
SH_VIS = [(x, sy * 10.0) for x in (-9.0, 22.0) for sy in (-1, 1)]
H_PLOT = 8.0                          # plots sous la Mega (les têtes des 4 vis passent dessous)
CAM_VIDE = 23.0                       # vide au-dessus du dos de la tête : la pince (44 mm de haut) passe dessous
Y_COLLIER = 28.0                      # les 2 colliers de serrage, à y = ±28 (entre la rotule et les bouts)

def support_haut_dessus(z=None):
    """Coquille du dessus + plateau de la Mega. Imprimer le plateau à plat sur le lit (la demi-gorge en haut).
    La Mega se visse sur 6 plots (auto-taraudeuses M3 x 8), après les 4 vis de serrage (têtes sous la carte)."""
    if z is None: z = H_BARRE
    L, W, trous_carte, r_vis = MEGA
    z0, z1 = z + SH_JOINT, z + BARRE_D / 2 + 4
    s = B(SH_X0, SH_X1, -SH_Y, SH_Y, z0, z1)
    s = s.fuse(B(-L / 2 - 8, L / 2 + 8, -W / 2 - 5, W / 2 + 5, z1 - 0.01, z1 + 4))
    for hx, hy in trous_carte:
        px, py = hx - L / 2, hy - W / 2
        s = s.fuse(C((px, py, z1 + 3.99), (0, 0, 1), 3.0, H_PLOT))
        s = s.cut(C((px, py, z1 + 1), (0, 0, 1), r_vis, 3 + H_PLOT))
    s = s.cut(C((SH_X0 - 1, 0, z), (1, 0, 0), BARRE_D / 2 + 0.1, SH_X1 - SH_X0 + 2))  # demi-gorge de la barre
    for x, y in SH_VIS:
        s = s.cut(C((x, y, z0 - 1), (0, 0, 1), TROU_M3 / 2, 20))
    return s.clean()

def _cotes_berceau(z):
    z0 = z - BARRE_D / 2 - 6                  # dessous de la coquille = dessus du toit
    zt = z0 - 3                               # dessous du toit
    zf = zt - CAM_VIDE - CAM_P                # face avant de la caméra, posée sur les rebords
    return z0, zt, zf

def support_haut_dessous(z=None):
    """Coquille du dessous + berceau de la caméra (tête de 70 x 26, objectif vers le bas, grand côté selon Y).
    La tête repose par ses 2 bouts sur 2 rebords (son poids la tient), contre une paroi du côté -X ; le côté +X
    est ouvert pour la rotule et la pince. 2 colliers de serrage (y = ±28) font le tour : dessus du toit, paroi -X,
    sous la face avant (hors de l'objectif), puis remontent devant le grand côté +X de la tête. Rien n'est vissé
    ni percé dans la caméra. Imprimer dans ce sens : rebords sur le lit, demi-gorge en haut (le toit est un pont)."""
    if z is None: z = H_BARRE
    z1 = z - SH_JOINT
    z0, zt, zf = _cotes_berceau(z)
    xi, yi = CAM_XI, CAM_YI
    s = B(SH_X0, SH_X1, -SH_Y, SH_Y, z0 - 0.01, z1)
    s = s.fuse(B(SH_X0, SH_X1, -yi - 3, yi + 3, zt, z0))                                 # toit
    s = s.fuse(B(SH_X0, -xi, -yi - 3, yi + 3, zf - 2.5, zt + 0.01))                      # paroi côté -X
    for sy in (-1, 1):
        y0, y1 = sorted((sy * yi, sy * (yi + 3)))
        s = s.fuse(B(SH_X0, SH_X1, y0, y1, zf - 2.5, zt + 0.01))                         # paroi d'un bout
        r0, r1 = sorted((sy * (yi - 6), sy * yi))
        s = s.fuse(B(-xi - 0.01, xi, r0, r1 + sy * 0.01, zf - 2.5, zf))                  # rebord sous le bout de la tête
        s = s.cut(B(-4, 4, y0 - 1, y1 + 1, zf + 3, zt - 2))                              # fente : câble sortant par un bout
        yc = sy * Y_COLLIER                                                               # guides des colliers
        s = s.cut(B(SH_X0 - 1, SH_X1 + 1, yc - 1.75, yc + 1.75, z0 - 1, z0 + 0.01))       # sur le toit
        s = s.cut(B(SH_X0 - 1, SH_X0 + 1, yc - 1.75, yc + 1.75, zf - 3.5, z0 + 1))        # le long de la paroi -X
    s = s.cut(C((SH_X0 - 1, 0, z), (1, 0, 0), BARRE_D / 2 + 0.1, SH_X1 - SH_X0 + 2))  # demi-gorge de la barre
    for x, y in SH_VIS:
        s = s.cut(C((x, y, z0 - 4), (0, 0, 1), 1.25, z1 - z0 + 5))                      # avant-trous (vis auto-taraudeuses)
    return s.clean()

def camera_haut(z=None):
    """Encombrement de la caméra (achat) : tête, objectif, rotule et pince ; et hauteur de la face avant."""
    if z is None: z = H_BARRE
    _, _, zf = _cotes_berceau(z)
    h, l = CAM_H / 2, CAM_L / 2
    tete = B(-h, h, -l, l, zf, zf + CAM_P)
    tete = tete.fuse(C((0, 0, zf - CAM_OBJ), (0, 0, 1), 9.5, CAM_OBJ + 0.01))
    tete = tete.fuse(B(h - 0.01, h + 8, -6.75, 6.75, zf + 2.8, zf + 16.6))               # rotule
    tete = tete.fuse(B(h + 8, h + 25, -19.5, 19.5, zf - 1.4, zf + 41.8))                 # pince (dépliée)
    return tete, zf

# ---------------------------------------------------------------- COURROIES
def brins(xc=0.0, yg=0.0):
    """Brins droits des 2 courroies (lignes primitives), pour le contrôle (pas exportés en STEP).
    Renvoie {"A": [...], "B": [...]}, chaque brin = (point de départ, point d'arrivée), en mm.
    Courroie A (haute) : chariot -> poulie Y gauche -> moteur A arrière gauche (demi-tour) ->
      redescend à l'extérieur -> renvoi avant gauche -> longe l'avant -> renvoi avant droit ->
      poulie Y droite -> chariot.
    Courroie B (basse) : symétrique (moteur B arrière droit)."""
    r, yi = R_PAS, yg + IDL_DY
    out = {}
    for nom, k, z, yf in (("A", -1, Z_COURROIE_HAUT, Y_AV_A), ("B", 1, Z_COURROIE_BAS, Y_AV_B)):
        # k = côté du moteur (-1 gauche pour A, +1 droite pour B)
        P = lambda x, y: (x, y, z)
        out[nom] = [
            (P(xc + k * 22, yi - r), P(k * IDL_X, yi - r)),                               # barre, côté moteur
            (P(k * (IDL_X + r), yi), P(k * (IDL_X + r), Y_MOTEUR)),                     # vers le moteur
            (P(k * (X_MOTEUR + r), Y_MOTEUR), P(k * (X_MOTEUR + r), yf)),               # retour extérieur vers l'avant
            (P(k * X_MOTEUR, yf - r), P(-k * IDL_X, yf - r)),                           # le long de l'avant
            (P(-k * (IDL_X + r), yf), P(-k * (IDL_X + r), yi)),                          # remonte vers la poulie Y
            (P(-k * IDL_X, yi + r), P(xc - k * 22, yi + r)),                             # barre, côté opposé
        ]
    return out

def longueur_courroie(nom):
    """Longueur totale (brins droits + arcs enroulés sur les poulies) à la position centrale."""
    droits = sum(math.dist(a, b) for a, b in brins()[nom])
    arcs = R_PAS * (math.pi / 2 * 4 + math.pi)       # 4 quarts de tour + 1 demi-tour (moteur)
    return droits + arcs

def courroies_solides(xc=0.0, yg=0.0, raccourci=1.0):
    sol = []
    for nom, liste in brins(xc, yg).items():
        for a, b in liste:
            d = [b[i] - a[i] for i in range(3)]; L = math.hypot(*d)
            u = [c / L for c in d]
            a2 = [a[i] + u[i] * raccourci for i in range(3)]
            if abs(u[0]) > 0.5:
                x0, x1 = sorted((a2[0], a2[0] + u[0] * (L - 2 * raccourci)))
                sol.append(B(x0, x1, a[1] - 0.7, a[1] + 0.7, a[2] - 3, a[2] + 3))
            else:
                y0, y1 = sorted((a2[1], a2[1] + u[1] * (L - 2 * raccourci)))
                sol.append(B(a[0] - 0.7, a[0] + 0.7, y0, y1, a[2] - 3, a[2] + 3))
    return sol

# ---------------------------------------------------------------- PLATEAU : 3D ET DÉCOUPE LASER
def couche_bois(z0):
    """Une couche de contreplaqué, vue assemblée (3D) : carré de CADRE évidé d'un carré d'OUVERTURE, sans trou.
    Pour la découpe, chaque couche est en 4 pièces : voir pieces_bois()."""
    c, o = CADRE / 2, OUVERTURE / 2
    s = B(-c, c, -c, c, z0, z0 + EP_COUCHE).cut(B(-o, o, -o, o, z0 - 1, z0 + EP_COUCHE + 1))
    for x, y in ((0, -o), (0, o), (-o, 0), (o, 0)):
        s = s.cut(C((x, y, z0 - 1), (0, 0, 1), ENCOCHE_R, EP_COUCHE + 2))
    return s

REPERE = 3.0          # demi-longueur des branches de la croix gravée à chaque vis
BORD_VIS = 6.0        # distance minimale d'une vis à bois au bord d'une bande (sinon le contreplaqué éclate)

def _croix(msp, x, y, couche):
    msp.add_line((x - REPERE, y), (x + REPERE, y), dxfattribs={"layer": couche})
    msp.add_line((x, y - REPERE), (x, y + REPERE), dxfattribs={"layer": couche})

# ---------------------------------------------------------------- DÉCOUPE LASER EN BANDES
# Le plateau (840 mm) ne rentre pas dans la découpeuse du fablab (Trotec Speedy 400 : 1000 x 610 mm).
# Chaque couche est donc découpée en 4 pièces, avec des joints à des endroits différents dans les 2 couches :
# une fois collées, chaque joint est recouvert par une bande entière de l'autre couche.
LASER_X, LASER_Y = 1000.0, 610.0     # zone de découpe de la machine
JOINT_BAS_X = 250.0                  # joints de la couche du bas, à |x| = 250 (loin de tous les écrous)
ESPACE_DECOUPE = 6.0                 # écart entre deux pièces sur une plaque
MARGE_PLAQUE = 5.0                   # marge au bord de la plaque

def pieces_bois():
    """Les 8 pièces des 2 couches (polygones shapely, coordonnées du robot) et leur placement sur les plaques :
    {couche: [(nom, polygone, rotation en degrés, (x, y) du coin bas gauche sur la plaque)]}.
    Haut : bandes avant/arrière de 840, bandes gauche/droite de 640 entre elles (joints aux coins, |y| = 320).
    Bas : 2 « C » gauche/droite de 840 (avec des retours de 70 mm), bandes avant/arrière de 500 au milieu."""
    from shapely.geometry import box, Point
    c, o, j = CADRE / 2, OUVERTURE / 2, JOINT_BAS_X
    encoches = [Point(x, y).buffer(ENCOCHE_R, 24) for x, y in ((0, -o), (0, o), (-o, 0), (o, 0))]
    def net(g):
        for e in encoches:
            g = g.difference(e)
        return g
    M, E = MARGE_PLAQUE, ESPACE_DECOUPE
    haut = [("HAUT avant", box(-c, -c, c, -o), 0), ("HAUT arriere", box(-c, o, c, c), 0),
            ("HAUT gauche", box(-c, -o, -o, o), 90), ("HAUT droite", box(o, -o, c, o), 90)]
    bas = [("BAS gauche", box(-c, -c, -j, c).difference(box(-o, -o, -j, o)), 90),
           ("BAS droite", box(j, -c, c, c).difference(box(j, -o, o, o)), 90),
           ("BAS avant", box(-j, -c, j, -o), 0), ("BAS arriere", box(-j, o, j, c), 0)]
    out = {}
    for couche, liste in (("haut", haut), ("bas", bas)):
        y, rangee = M, []
        for nom, g, rot in liste:       # une pièce par rangée, empilées
            g = net(g)
            from shapely import affinity
            b = affinity.rotate(g, rot, origin=(0, 0)).bounds
            rangee.append((nom, g, rot, (M, y)))
            y += (b[3] - b[1]) + E
        out[couche] = rangee
    return out

def _place(nom_rot_pos, geom):
    """Transforme une géométrie des coordonnées du robot vers celles de la plaque (même mouvement que la pièce)."""
    from shapely import affinity
    _, piece, rot, (px, py) = nom_rot_pos
    b = affinity.rotate(piece, rot, origin=(0, 0)).bounds
    return affinity.translate(affinity.rotate(geom, rot, origin=(0, 0)), px - b[0], py - b[1])

def decoupe_laser(out_laser):
    """Écrit une plaque DXF par couche (pièces déjà placées), vérifie les dimensions et la distance des vis
    aux bords, et dessine l'aperçu. Calques : DECOUPE (rouge) = à couper ; GRAVURE (bleu) = gravure légère.
    Aucun trou : la position de chaque vis à bois est une petite croix gravée sur la couche du haut."""
    import ezdxf
    from shapely.geometry import Point, box
    from shapely import affinity
    for vieux in ("couche_haut_trous_et_gravure.dxf", "couche_bas_logements_ecrous.dxf"):
        if os.path.exists(os.path.join(out_laser, vieux)):
            os.remove(os.path.join(out_laser, vieux))
    trous = [p for l in TROUS_BOIS.values() for p in l]
    plaques, rapport = {}, []
    for i, (couche, liste) in enumerate(pieces_bois().items(), start=1):
        doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
        doc.layers.add("DECOUPE", color=1); doc.layers.add("GRAVURE", color=5)
        msp = doc.modelspace()
        dessin = {"decoupe": [], "trous": [], "gravure": [], "textes": []}
        compte = 0
        for item in liste:
            nom, piece = item[0], item[1]
            p = _place(item, piece)
            msp.add_lwpolyline(list(p.exterior.coords), close=True, dxfattribs={"layer": "DECOUPE"})
            dessin["decoupe"].append(p)
            for x, y in trous:      # la vis traverse la couche du haut et entre dans celle du bas : contrôle dans les 2
                if not piece.contains(Point(x, y)):
                    continue
                compte += 1
                marge = piece.boundary.distance(Point(x, y))
                assert marge >= BORD_VIS, f"{nom} : vis ({x:.1f}, {y:.1f}) à {marge:.1f} mm du bord"
                if couche == "haut":
                    q = _place(item, Point(x, y))
                    _croix(msp, q.x, q.y, "GRAVURE")
                    dessin["trous"].append((q.x, q.y))
            # nom de la pièce, gravé (face du dessus) : sert au repérage pendant le collage.
            # Placé à l'endroit le plus éloigné des trous, des empreintes et du texte « AVANT ».
            obst = [Point(x, y).buffer(4) for x, y in trous] + [box(*(lambda e: (e[0], e[2], e[1], e[3]))(e)) for e in EMPREINTES.values()]
            obst.append(box(-95, -382, 95, -358))          # texte « AVANT DU ROBOT », centré
            demi = (75, 6) if item[2] == 0 else (6, 75)    # encombrement de l'étiquette (horizontale sur la plaque)
            interieur = piece.buffer(-9)
            bx0, by0, bx1, by1 = interieur.bounds
            meilleur, score = interieur.representative_point(), -1e9
            for k in range(41):
                for m in range(9):
                    pt = Point(bx0 + (bx1 - bx0) * k / 40, by0 + (by1 - by0) * m / 8)
                    if not interieur.contains(pt):
                        continue
                    lab = box(pt.x - demi[0], pt.y - demi[1], pt.x + demi[0], pt.y + demi[1])
                    if not piece.contains(lab):
                        continue
                    d = min(min(o_.distance(lab) for o_ in obst), 30) - 0.01 * pt.distance(piece.centroid)
                    if d > score:
                        meilleur, score = pt, d
            c0 = _place(item, meilleur)
            etiquette = nom + " (face dessus)"
            msp.add_text(etiquette, height=6, dxfattribs={"layer": "GRAVURE"}).set_placement(
                (c0.x, c0.y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
            dessin["textes"].append((c0.x, c0.y, etiquette, 6))
            if couche == "haut":       # gabarit de montage : empreinte et nom de chaque pièce imprimée, « AVANT »
                for n_e, (a0, a1, b0, b1) in EMPREINTES.items():
                    r = box(a0, b0, a1, b1)
                    if not piece.contains(r.centroid):
                        continue
                    assert piece.buffer(0.01).contains(r), f"l'empreinte de {n_e} est coupée par un joint"
                    rr = _place(item, r)
                    msp.add_lwpolyline(list(rr.exterior.coords), close=True, dxfattribs={"layer": "GRAVURE"})
                    dessin["gravure"].append(rr)
                    cc = rr.centroid
                    msp.add_text(n_e.replace("_", " "), height=4, dxfattribs={"layer": "GRAVURE"}).set_placement(
                        (cc.x, cc.y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
                    dessin["textes"].append((cc.x, cc.y, n_e.replace("_", " "), 4))
                if piece.contains(Point(0, -(CADRE / 2 + OUVERTURE / 2) / 2 - 25)):
                    a = _place(item, Point(0, -(CADRE / 2 + OUVERTURE / 2) / 2))
                    msp.add_text("AVANT DU ROBOT", height=12, dxfattribs={"layer": "GRAVURE"}).set_placement(
                        (a.x, a.y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
                    dessin["textes"].append((a.x, a.y, "AVANT DU ROBOT", 12))
        assert compte == len(trous), f"couche {couche} : {compte} trous placés sur {len(trous)}"
        tout = dessin["decoupe"]
        W = max(g.bounds[2] for g in tout) + MARGE_PLAQUE
        H = max(g.bounds[3] for g in tout) + MARGE_PLAQUE
        assert W <= LASER_X and H <= LASER_Y, f"plaque {couche} {W:.0f} x {H:.0f} trop grande pour la machine"
        for a_ in range(len(tout)):
            for b_ in range(a_ + 1, len(tout)):
                assert tout[a_].distance(tout[b_]) >= ESPACE_DECOUPE - 0.01, "deux pièces se touchent"
        nom_f = f"plaque_{i}_couche_{couche}.dxf"
        doc.saveas(os.path.join(out_laser, nom_f))
        plaques[couche] = (W, H, dessin)
        rapport.append(f"{nom_f} : {len(liste)} pièces, plaque de {W:.0f} x {H:.0f} mm, aucun trou"
                       + (f", {compte} repères de vis gravés" if couche == "haut" else ""))
    _apercu_decoupe(plaques, os.path.join(out_laser, "apercu_decoupe.png"))
    return rapport

def _apercu_decoupe(plaques, chemin):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, RegularPolygon, Circle
    fig, axs = plt.subplots(2, 1, figsize=(11, 13))
    for ax, (couche, (W, H, d)) in zip(axs, plaques.items()):
        ax.add_patch(Rectangle((0, 0), LASER_X, LASER_Y, fill=False, ls=":", ec="#999", lw=1))
        ax.text(LASER_X - 5, LASER_Y - 8, "zone de la machine 1000 x 610", ha="right", va="top", fontsize=8, color="#888")
        ax.add_patch(Rectangle((0, 0), W, H, fill=False, ls="--", ec="#555", lw=1))
        for g in d["decoupe"]:
            x, y = g.exterior.xy; ax.fill(x, y, fc="#ead2ac", ec="#c62828", lw=1.2)
        for g in d["gravure"]:
            x, y = g.exterior.xy; ax.plot(x, y, color="#1f5fbf", lw=0.8)
        for x, y in d["trous"]:
            ax.plot([x - 6, x + 6], [y, y], color="#1f5fbf", lw=0.8); ax.plot([x, x], [y - 6, y + 6], color="#1f5fbf", lw=0.8)
        for x, y, t, h in d["textes"]:
            ax.text(x, y, t, ha="center", va="center", fontsize=4 + h * 0.6, color="#1f5fbf")
        ax.set_title(f"Plaque {'1 – couche du HAUT (gravure : empreintes + repères de vis)' if couche == 'haut' else '2 – couche du BAS (contours seuls)'}"
                     f" : bois de {W:.0f} x {H:.0f} mm minimum", fontsize=12)
        ax.set_xlim(-10, LASER_X + 10); ax.set_ylim(-10, LASER_Y + 10); ax.set_aspect("equal"); ax.axis("off")
    plt.tight_layout(); fig.savefig(chemin, dpi=110); plt.close(fig)

# ---------------------------------------------------------------- PLATEAU EN PLASTIQUE (21/10) : 1 COUCHE, 2 PIÈCES
# Le cadre de 840 est coupé en 2 « U » (avant et arrière), joints au milieu des bandes latérales (y = 0) :
# chaque U fait 840 x 434 mm et rentre dans la machine. Chaque joint est tenu par une queue d'aronde (découpée)
# et recouvert par 2 pièces imprimées vissées des deux côtés : le pied du portique (déjà là) et une éclisse.
# Les trous sont découpés au laser (plus de perçage à la main) : Ø 3,3, taraudés M4 (ou vis à bois dans un plastique tendre).

def eclisse(nom, sx):
    """Plaque imprimée de 4 mm vissée à cheval sur le joint d'une bande latérale (2 vis de chaque côté)."""
    x0, x1 = sorted((sx * 323.0, sx * 387.0))
    s = B(x0, x1, -32, 32, Z_BOIS, Z_BOIS + EP_SEMELLE)
    trous = [(sx * 331.0, -24.0), (sx * 331.0, 24.0), (sx * 379.0, -24.0), (sx * 379.0, 24.0)]
    for x, y in trous:
        s = trou_vis_bois(s, x, y)
    TROUS_BOIS[nom] = trous
    EMPREINTES[nom] = (x0, x1, -32, 32)
    return s.clean()

def pieces_plaque():
    """Les 2 pièces du plateau (polygones shapely, coordonnées du robot) : {"AVANT": ..., "ARRIERE": ...}.
    Les queues d'aronde dépassent de la pièce avant et entrent dans la pièce arrière."""
    from shapely.geometry import box, Polygon
    c, o = CADRE / 2, OUVERTURE / 2
    w0, w1, h = QUEUE
    queues = [Polygon([(sx * QUEUE_X - w0 / 2, -0.01), (sx * QUEUE_X + w0 / 2, -0.01),
                       (sx * QUEUE_X + w1 / 2, h), (sx * QUEUE_X - w1 / 2, h)]) for sx in (-1, 1)]
    ouverture = box(-o, -o, o, o)
    avant = box(-c, -c, c, 0).difference(ouverture)
    arriere = box(-c, 0, c, c).difference(ouverture)
    for q in queues:
        avant, arriere = avant.union(q), arriere.difference(q)
    return {"AVANT": avant, "ARRIERE": arriere}

def plaque_3d():
    """Le plateau assemblé (3D, pour l'assemblage et le contrôle) : cadre évidé, percé aux positions des vis."""
    c, o = CADRE / 2, OUVERTURE / 2
    s = B(-c, c, -c, c, 0, EP_PLAQUE).cut(B(-o, o, -o, o, -1, EP_PLAQUE + 1))
    for x, y in (p for l in TROUS_BOIS.values() for p in l):
        s = s.cut(C((x, y, -1), (0, 0, 1), TROU_PLAQUE / 2, EP_PLAQUE + 2))
    return s

REPERES_CAMERA = [(-250.0, -370.0), (250.0, -370.0), (-250.0, 370.0), (250.0, 370.0)]   # carrés gravés de 40 mm

def decoupe_plaque(out_dir):
    """Un DXF par pièce (pièce à l'échelle 1, coin bas gauche à (5, 5)), contrôles et aperçu.
    Calques : GRAVURE (bleu, en premier) ; TROUS (vert, ensuite) ; DECOUPE (rouge, contour, en dernier)."""
    import ezdxf
    from shapely.geometry import Point, box
    from shapely import affinity
    os.makedirs(out_dir, exist_ok=True)
    trous = [p for l in TROUS_BOIS.values() for p in l]
    pieces = pieces_plaque()
    rapport, apercu, places = [], [], 0
    for i, (nom, piece) in enumerate(pieces.items(), start=1):
        b = piece.bounds
        dx, dy = MARGE_PLAQUE - b[0], MARGE_PLAQUE - b[1]
        T = lambda g: affinity.translate(g, dx, dy)
        doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
        doc.layers.add("DECOUPE", color=1); doc.layers.add("TROUS", color=3); doc.layers.add("GRAVURE", color=5)
        msp = doc.modelspace()
        d = {"piece": T(piece), "trous": [], "gravure": [], "textes": []}
        msp.add_lwpolyline(list(T(piece).exterior.coords), close=True, dxfattribs={"layer": "DECOUPE"})
        for interieur in T(piece).interiors:
            msp.add_lwpolyline(list(interieur.coords), close=True, dxfattribs={"layer": "DECOUPE"})
        for x, y in trous:
            if not piece.contains(Point(x, y)):
                continue
            marge = piece.boundary.distance(Point(x, y))
            assert marge >= BORD_TROU, f"{nom} : trou ({x:.1f}, {y:.1f}) à {marge:.1f} mm du bord"
            msp.add_circle((x + dx, y + dy), TROU_PLAQUE / 2, dxfattribs={"layer": "TROUS"})
            d["trous"].append((x + dx, y + dy)); places += 1
        def texte(s, x, y, h):
            msp.add_text(s, height=h, dxfattribs={"layer": "GRAVURE"}).set_placement(
                (x + dx, y + dy), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
            d["textes"].append((x + dx, y + dy, s, h))
        for n_e, (a0, a1, b0, b1) in EMPREINTES.items():      # empreinte de chaque pièce imprimée (coupée au joint si besoin)
            r = box(a0, b0, a1, b1).intersection(piece)
            if r.area < 1:
                continue
            for g in getattr(r, "geoms", [r]):
                msp.add_lwpolyline(list(T(g).exterior.coords), close=True, dxfattribs={"layer": "GRAVURE"})
                d["gravure"].append(T(g))
            cc = box(a0, b0, a1, b1).centroid
            if piece.contains(cc):
                texte(n_e.replace("_", " "), cc.x, cc.y, 4)
        for k, (x, y) in enumerate(REPERES_CAMERA, start=1):
            if piece.contains(Point(x, y)):
                r = box(x - 20, y - 20, x + 20, y + 20)
                assert all(r.distance(box(e[0], e[2], e[1], e[3])) > 3 for e in EMPREINTES.values()), "repère caméra sur une pièce"
                assert all(r.distance(Point(p)) > 5 for p in trous), "repère caméra sur un trou"
                msp.add_lwpolyline(list(T(r).exterior.coords), close=True, dxfattribs={"layer": "GRAVURE"})
                d["gravure"].append(T(r)); texte(f"CAMERA {k}", x, y, 5)
        if nom == "AVANT":
            texte("AVANT DU ROBOT (face dessus)", 0, -(CADRE / 2 + OUVERTURE / 2) / 2, 10)
        else:
            texte("ARRIERE (face dessus)", 0, 334, 7)
        W, H = b[2] - b[0] + 2 * MARGE_PLAQUE, b[3] - b[1] + 2 * MARGE_PLAQUE
        assert W <= LASER_X and H <= LASER_Y, f"pièce {nom} {W:.0f} x {H:.0f} trop grande pour la machine"
        nom_f = f"plaque_{i}_{nom.lower()}.dxf"
        doc.saveas(os.path.join(out_dir, nom_f))
        apercu.append((nom_f, W, H, d))
        rapport.append(f"{nom_f} : plaque de {W:.0f} x {H:.0f} mm, {len(d['trous'])} trous Ø {TROU_PLAQUE}")
    assert places == len(trous), f"{places} trous placés sur {len(trous)}"
    _apercu_plaque(apercu, os.path.join(out_dir, "apercu_decoupe.png"))
    return rapport

def _apercu_plaque(apercu, chemin):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Circle
    fig, axs = plt.subplots(2, 1, figsize=(11, 13))
    for ax, (nom_f, W, H, d) in zip(axs, apercu):
        ax.add_patch(Rectangle((0, 0), LASER_X, LASER_Y, fill=False, ls=":", ec="#999", lw=1))
        ax.text(LASER_X - 5, LASER_Y - 8, f"zone de la machine {LASER_X:.0f} x {LASER_Y:.0f}", ha="right", va="top", fontsize=8, color="#888")
        g = d["piece"]
        ax.fill(*g.exterior.xy, fc="#cfe3ef", ec="#c62828", lw=1.2)
        for h in g.interiors:
            ax.fill(*h.xy, fc="white", ec="#c62828", lw=1.2)
        for r in d["gravure"]:
            ax.plot(*r.exterior.xy, color="#1f5fbf", lw=0.8)
        for x, y in d["trous"]:
            ax.add_patch(Circle((x, y), 3, fc="none", ec="#2e7d32", lw=1))
        for x, y, s, h in d["textes"]:
            ax.text(x, y, s, ha="center", va="center", fontsize=3 + h * 0.6, color="#1f5fbf")
        ax.set_title(f"{nom_f} : plaque de {W:.0f} x {H:.0f} mm  (rouge = contour, vert = trous, bleu = gravure)", fontsize=11)
        ax.set_xlim(-10, LASER_X + 10); ax.set_ylim(-10, LASER_Y + 10); ax.set_aspect("equal"); ax.axis("off")
    plt.tight_layout(); fig.savefig(chemin, dpi=110); plt.close(fig)

def eprouvette_pince():
    """Pièce d'essai de la pince de courroie (5 min) : 3 fentes de 1,5 / 1,7 / 1,9 mm avec crans de PINCE_CRAN,
    imprimée à plat comme le chariot stylo. Garder la fente où la courroie entre en poussant et ne ressort plus
    en tirant ; reporter dans PINCE_FENTE. Repères sur le dessus : 1, 2 ou 3 encoches."""
    s = B(0, 16, 0, 30, 0, 10)
    for i, f in enumerate((1.5, 1.7, 1.9)):
        y = 6 + 9 * i
        fente = B(-1, 17, y - f / 2, y + f / 2, 1.7, 8.3)
        for k in range(8):
            xk = 0.5 + 2 * k
            fente = fente.cut(B(xk, xk + PINCE_CRAN, y - f / 2, y - f / 2 + 0.75, 1, 9))
        s = s.cut(fente)
        for k in range(i + 1):
            s = s.cut(B(3 + 2.2 * k, 4 + 2.2 * k, y - 0.5, y + 0.5, 9, 11))
    return s.clean()

# ---------------------------------------------------------------- CONTRÔLES
def pieces_mobiles(xc, yg, pieces):
    """Toutes les pièces qui bougent, pour une position (xc, yg) du stylo."""
    mob = [chariot_y(-1, yg), chariot_y(1, yg), chariot_stylo(xc, yg), pignon_stylo(xc, yg), porte_stylo(xc, yg)]
    for dy in (-XROD_DY, XROD_DY):
        mob.append(C((-355, yg + dy, Z_TIGE), (1, 0, 0), TIGE_D / 2, 710))
    for sx in (-1, 1):
        for z in (Z_COURROIE_BAS, Z_COURROIE_HAUT):
            mob.append(C((sx * IDL_X, yg + IDL_DY, z - POULIE_FOLLE_EP / 2), (0, 0, 1), POULIE_FOLLE_D / 2, POULIE_FOLLE_EP))
    return mob

def controle_interferences(fixes, pieces):
    """Vérifie, aux 4 coins et au centre de la course, qu'aucune pièce mobile ne touche une pièce fixe."""
    pb = []
    for xc, yg in ((-300, -300), (300, -300), (-300, 300), (300, 300), (0, 0)):
        for i, m in enumerate(pieces_mobiles(xc, yg, pieces)):
            for nom, f in fixes.items():
                v = m.intersect(f).Volume()
                if v > 0.5:
                    pb.append((xc, yg, i, nom, round(v, 1)))
    return pb

QUANTITES = {"entretoise_poulies": 2}     # pièces à imprimer en plusieurs exemplaires
PAS_IMPRIMEES = {"assemblage_complet", "plaque_plastique", "plaque_couche_bas", "plaque_couche_haut"}

def dossier_a_reimprimer(out, ref, nom_dossier="a_reimprimer_depuis_v5"):
    """Compare chaque STEP de `out` à celui de la version imprimée (`ref`) et copie dans out/nom_dossier
    les pièces nouvelles ou dont la forme a changé, avec une liste (LISTE.md)."""
    import shutil
    dest = os.path.join(out, nom_dossier)
    shutil.rmtree(dest, ignore_errors=True); os.makedirs(dest)
    lignes = []
    for f in sorted(os.listdir(out)):
        n = f[:-5]
        if not f.endswith(".step") or n in PAS_IMPRIMEES:
            continue
        neuf = cq.importers.importStep(os.path.join(out, f)).val()
        if not os.path.exists(os.path.join(ref, f)):
            etat = "nouvelle"
        else:
            vieux = cq.importers.importStep(os.path.join(ref, f)).val()
            b1, b2 = neuf.BoundingBox(), vieux.BoundingBox()
            pareil = abs(neuf.Volume() - vieux.Volume()) < 0.01 and all(
                abs(a - b) < 0.01 for a, b in zip((b1.xmin, b1.xmax, b1.ymin, b1.ymax, b1.zmin, b1.zmax),
                                                  (b2.xmin, b2.xmax, b2.ymin, b2.ymax, b2.zmin, b2.zmax)))
            if pareil:
                pareil = neuf.cut(vieux).Volume() + vieux.cut(neuf).Volume() < 0.01
            if pareil:
                continue
            etat = "modifiée"
        shutil.copy(os.path.join(out, f), dest)
        lignes.append(f"| {n} | {QUANTITES.get(n, 1)} | {etat} |")
    retirees = [f[:-5] for f in sorted(os.listdir(ref)) if f.endswith(".step") and f[:-5] not in PAS_IMPRIMEES
                and not os.path.exists(os.path.join(out, f))]
    with open(os.path.join(dest, "LISTE.md"), "w", encoding="utf-8") as fh:
        fh.write("# Pièces à imprimer (changées depuis la v5 du 19/10)\n\n| Pièce | Qté | État |\n|---|---|---|\n")
        fh.write("\n".join(lignes) + "\n")
        if retirees:
            fh.write("\nPièces supprimées (ne plus imprimer) : " + ", ".join(retirees) + "\n")
    return lignes, retirees

def main(out, out_laser):
    import shutil
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True); os.makedirs(out_laser, exist_ok=True)
    TROUS_BOIS.clear(); EMPREINTES.clear()
    pieces = {}
    pieces["support_avant_gauche"] = support("support_avant_gauche", -1, -1, False)
    pieces["support_avant_droit"] = support("support_avant_droit", 1, -1, False)
    pieces["support_arriere_gauche"] = support("support_arriere_gauche", -1, 1, True)
    pieces["support_arriere_droit"] = support("support_arriere_droit", 1, 1, True)
    pieces["glissiere_moteur_gauche"] = glissiere_moteur(-1)
    pieces["glissiere_moteur_droite"] = glissiere_moteur(1)
    # moteur A (courroie haute) à l'arrière gauche, moteur B (courroie basse) à l'arrière droit
    pieces["adaptateur_palonnier"] = adaptateur_palonnier(-1, Y_MOTEUR)
    pieces["poulie_motrice_haute_gauche"] = poulie_motrice(-1, Y_MOTEUR, Z_COURROIE_HAUT)
    pieces["poulie_motrice_basse_droite"] = poulie_motrice(1, Y_MOTEUR, Z_COURROIE_BAS)
    pieces["chariot_y_gauche"] = chariot_y(-1)
    pieces["chariot_y_droit"] = chariot_y(1)
    pieces["entretoise_poulies"] = entretoise().translate(V(-IDL_X, IDL_DY, Z_COURROIE_BAS + POULIE_FOLLE_EP / 2))
    pieces["chariot_stylo"] = chariot_stylo()
    pieces["pignon_stylo"] = pignon_stylo()
    pieces["porte_stylo"] = porte_stylo()
    pieces["pied_portique_gauche"] = pied_portique("pied_portique_gauche", -1)
    pieces["pied_portique_droit"] = pied_portique("pied_portique_droit", 1)
    pieces["tete_portique_gauche"] = tete_portique(-1)
    pieces["tete_portique_droite"] = tete_portique(1)
    pieces["support_haut_dessus"] = support_haut_dessus()          # 21/10 : la Mega monte sur la barre
    pieces["support_haut_dessous"] = support_haut_dessous()
    pieces["support_raspberry_pi"] = support_carte("support_raspberry_pi", POS_PI, PI, TOURNE_PI)
    pieces["serre_cable"] = serre_cable("serre_cable")
    pieces["eclisse_gauche"] = eclisse("eclisse_gauche", -1)
    pieces["eclisse_droite"] = eclisse("eclisse_droite", 1)
    for n, s in pieces.items():
        assert s.isValid(), n
        cq.exporters.export(cq.Workplane().add(s), os.path.join(out, n + ".step"))
    cq.exporters.export(cq.Workplane().add(eprouvette()), os.path.join(out, "eprouvette_tolerances.step"))
    cq.exporters.export(cq.Workplane().add(eprouvette_pince()), os.path.join(out, "eprouvette_pince.step"))

    # bois : 2 couches + plaque centrale (3D pour l'assemblage) et fichiers de découpe laser
    # plateau : 1 plaque de plastique en 2 pièces (les DXF de l'ancien plateau bois restent dans decoupe_laser/, non régénérés)
    bois = {"plaque_plastique": plaque_3d()}
    cq.exporters.export(cq.Workplane().add(bois["plaque_plastique"]), os.path.join(out, "plaque_plastique.step"))
    for ligne in decoupe_plaque(out_laser):
        print("découpe laser :", ligne)

    # assemblage complet (pièces imprimées en orange, bois en beige, achats en gris)
    tout = [pieces[n] for n in pieces if n not in ("entretoise_poulies", "adaptateur_palonnier")]
    tout += [pieces["entretoise_poulies"], mirror_x(pieces["entretoise_poulies"]),
             pieces["adaptateur_palonnier"], adaptateur_palonnier(1, Y_MOTEUR)]
    achat = []
    for sx in (-1, 1):
        achat.append(C((sx * Y_TIGE_X, -380, Z_TIGE), (0, 1, 0), TIGE_D / 2, 380 + AXE_CADRE - COIN / 2 + PROF_TIGE_ARR))  # tiges Y
    for dy in (-XROD_DY, XROD_DY):
        achat.append(C((-355, dy, Z_TIGE), (1, 0, 0), TIGE_D / 2, 710))                        # tiges X
    moteurs = []
    for sx in (-1, 1):                                                                         # XL330 A et B
        ax = sx * X_MOTEUR
        x0, x1 = sorted((ax + sx * XL_HORN_FROM_END, ax - sx * (XL_L - XL_HORN_FROM_END)))
        za = Z_ASSISE + DZ_MOTEUR[sx]
        moteurs.append(B(x0, x1, Y_MOTEUR - XL_W / 2, Y_MOTEUR + XL_W / 2, za, za + XL_H))
        moteurs.append(C((ax, Y_MOTEUR, za + XL_H), (0, 0, 1), XL_HORN_D / 2, XL_HORN_T))
    achat += moteurs
    zb_m = Z_PIGNON_AXE - XL_HORN_FROM_END
    achat.append(B(X_PIGNON - XL_W / 2, X_PIGNON + XL_W / 2, Y_FACE_MOTEUR, Y_FACE_MOTEUR + XL_H, zb_m, zb_m + XL_L))  # XL330 levée
    achat.append(C((0, 0, 2), (0, 0, 1), STYLO_D / 2, 130))                                    # stylo
    for sx in (-1, 1):                                                                         # poulies des chariots Y
        for z in (Z_COURROIE_BAS, Z_COURROIE_HAUT):
            achat.append(C((sx * IDL_X, IDL_DY, z - POULIE_FOLLE_EP / 2), (0, 0, 1), POULIE_FOLLE_D / 2, POULIE_FOLLE_EP))
    renvois = []
    for sx in (-1, 1):                                                                         # 4 poulies de renvoi avant
        for xp, yp, zc in renvois_avant(sx):
            renvois.append(C((xp, yp, zc - POULIE_FOLLE_EP / 2), (0, 0, 1), POULIE_FOLLE_D / 2, POULIE_FOLLE_EP))
    achat += renvois
    tubes = [C((sx * X_MONTANT, 0, Z_BOIS + 4), (0, 0, 1), TUBE_D / 2, H_BARRE + 50) for sx in (-1, 1)]
    tubes.append(C((-longueur_barre() / 2, 0, H_BARRE), (1, 0, 0), BARRE_D / 2, longueur_barre()))
    achat += tubes
    for (L, W, _, _), (x0, y0) in ((PI, POS_PI),):                                             # Pi (encombrement)
        achat.append(B(x0, x0 + L, y0, y0 + W, Z_BOIS + EP_SEMELLE + H_ENTRETOISE, Z_BOIS + EP_SEMELLE + H_ENTRETOISE + 20))
    zm = H_BARRE + BARRE_D / 2 + 8 + H_PLOT                                                    # Mega + shield en haut
    achat.append(B(-MEGA[0] / 2, MEGA[0] / 2, -MEGA[1] / 2, MEGA[1] / 2, zm, zm + 30))
    achat.append(camera_haut()[0])

    asm = cq.Assembly()
    for i, s in enumerate(tout): asm.add(s, name=f"p{i}", color=cq.Color(0.95, 0.55, 0.1))
    asm.add(bois["plaque_plastique"], name="plaque_plastique", color=cq.Color(0.75, 0.85, 0.9))
    for i, s in enumerate(achat): asm.add(s, name=f"a{i}", color=cq.Color(0.55, 0.55, 0.6))
    asm.save(os.path.join(out, "assemblage_complet.step"))

    fixes = {n: pieces[n] for n in ("support_avant_gauche", "support_avant_droit", "support_arriere_gauche",
                                    "support_arriere_droit", "glissiere_moteur_gauche", "glissiere_moteur_droite",
                                    "pied_portique_gauche", "pied_portique_droit",
                                    "support_raspberry_pi", "serre_cable", "eclisse_gauche", "eclisse_droite",
                                    "poulie_motrice_haute_gauche", "poulie_motrice_basse_droite")}
    fixes["plaque"] = bois["plaque_plastique"]
    for i, m in enumerate(moteurs + renvois + tubes): fixes[f"achat_{i}"] = m
    comp = cq.Compound.makeCompound(tout + [bois["plaque_plastique"]] + achat)
    return pieces, comp, fixes

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    pieces, comp, fixes = main(os.path.join(here, "step"), os.path.join(here, "laser_cut"))
    print("OK :", len(pieces), "pièces imprimées exportées")
    nb = sum(len(v) for v in TROUS_BOIS.values())
    print("vis M4 x 12 tête fraisée (trous taraudés dans la plaque) :", nb)
    for n in ("A", "B"):
        print(f"courroie {n} : {longueur_courroie(n):.0f} mm")
    pb = controle_interferences(fixes, pieces)
    print("interférences :", pb if pb else "aucune")
    ref_v5 = os.path.join(here, "archive_v5_plateau_1910", "step")   # version imprimée précédente (non publiée)
    if os.path.isdir(ref_v5):
        lignes, retirees = dossier_a_reimprimer(os.path.join(here, "step"), ref_v5)
        print(f"à réimprimer : {len(lignes)} pièces dans step/a_reimprimer_depuis_v5/ ; supprimées : {', '.join(retirees) or 'aucune'}")
