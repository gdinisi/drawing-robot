"""
Planche du haut, version du 03/11 : la même que le 02/11 (planche_haut.py), découpable en bois ou en plexiglas.
Ajouts : emplacement de l'alim 5 V tenu par 2 colliers, et un aperçu coté. Les trous des têtes, de la Mega, de la Pi
et de la pince caméra ne bougent pas : les têtes déjà imprimées restent bonnes. Seules les fentes des colliers
de la caméra s'écartent de 2,5 mm.
Aucun trou ne dépend de l'épaisseur : le même DXF sert pour le bois et le plexi.
Pour relancer : ../.venv-cad/bin/python planche_haut_0311.py
"""
import os
import ezdxf
from planche_haut import (PLANCHE_X, PLANCHE_Y, MARGE, POS_MEGA, POS_PI, ENTRAXE_VIS, Z_PLANCHE, FENETRE_PINCE,
                          FENTE_COLLIER, trous_planche, _rect)
from robot_plateau import MEGA, PI, CAM_L, CAM_H, X_MONTANT

# ---------------------------------------------------------------- PARAMÈTRES
ALIM = (-340.0, -210.0, -35.0, 35.0)   # zone de l'alim (x0, x1, y0, y1) : 130 × 70, entre la tête gauche et la Mega
X_COLLIERS_ALIM = (-315.0, -235.0)     # 2 colliers qui font le tour de l'alim, selon Y
FENTE_ALIM = (5.5, 2.5)                # fente couchée selon X : le collier passe dessous selon Y
Y_COLLIER_CAM = 30.5                   # 28 le 02/11 : il ne restait que 1 mm de matière avec la fenêtre de la pince
BORD_MINI = 6.0                        # matière mini entre un trou et le bord (le plexi casse en dessous)
TROU_TROU_MINI = 3.0                   # matière mini entre 2 découpes


def fentes_camera():
    """Fenêtre de la pince et 4 fentes des colliers qui serrent la tête de la caméra sous la planche."""
    rects = [FENETRE_PINCE]
    w, h = FENTE_COLLIER
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (CAM_H / 2 + 3.0), sy * Y_COLLIER_CAM
            rects.append((x - w / 2, x + w / 2, y - h / 2, y + h / 2))
    return rects


def fentes_alim():
    w, h = FENTE_ALIM
    rects = []
    for x in X_COLLIERS_ALIM:
        for sy in (-1, 1):
            y = sy * (ALIM[3] + 3.0)
            rects.append((x - w / 2, x + w / 2, y - h / 2, y + h / 2))
    return rects


def toutes_les_decoupes():
    """Trous ronds (x, y, d, nom) et rectangles (x0, x1, y0, y1, nom), repère centré sur la planche."""
    rects = [(*r, "camera") for r in fentes_camera()] + [(*r, "alim") for r in fentes_alim()]
    return trous_planche(), rects


def dxf(chemin):
    """Calques : GRAVURE (bleu, en premier, facultatif) ; TROUS (vert, ensuite) ; DECOUPE (rouge, contour, en dernier)."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.layers.add("DECOUPE", color=1)
    doc.layers.add("TROUS", color=3)
    doc.layers.add("GRAVURE", color=5)
    msp = doc.modelspace()
    ox, oy = PLANCHE_X / 2 + MARGE, PLANCHE_Y / 2 + MARGE
    _rect(msp, ox - PLANCHE_X / 2, ox + PLANCHE_X / 2, oy - PLANCHE_Y / 2, oy + PLANCHE_Y / 2, "DECOUPE")
    trous, rects = toutes_les_decoupes()
    for x, y, d, _ in trous:
        msp.add_circle((ox + x, oy + y), d / 2, dxfattribs={"layer": "TROUS"})
    for x0, x1, y0, y1, _ in rects:
        _rect(msp, ox + x0, ox + x1, oy + y0, oy + y1, "TROUS")
    for (px, py), carte, texte in [(POS_MEGA, MEGA, "MEGA"), (POS_PI, PI, "PI")]:
        _rect(msp, ox + px, ox + px + carte[0], oy + py, oy + py + carte[1], "GRAVURE")
        msp.add_text(texte, height=8, dxfattribs={"layer": "GRAVURE"}).set_placement((ox + px + 30, oy + py + 22))
    _rect(msp, ox - CAM_H / 2, ox + CAM_H / 2, oy - CAM_L / 2, oy + CAM_L / 2, "GRAVURE")
    msp.add_text("CAMERA DESSOUS", height=5, dxfattribs={"layer": "GRAVURE"}).set_placement((ox - 24, oy + CAM_L / 2 + 3))
    _rect(msp, ox + ALIM[0], ox + ALIM[1], oy + ALIM[2], oy + ALIM[3], "GRAVURE")
    msp.add_text("ALIM 5 V", height=8, dxfattribs={"layer": "GRAVURE"}).set_placement((ox + ALIM[0] + 38, oy - 4))
    doc.saveas(chemin)


def controle(chemin):
    """Relit le DXF écrit et vérifie les distances entre découpes et au bord."""
    from shapely.geometry import Point, Polygon, box
    msp = ezdxf.readfile(chemin).modelspace()
    contours = list(msp.query('LWPOLYLINE[layer=="DECOUPE"]'))
    assert len(contours) == 1 and contours[0].closed
    plaque = Polygon([(p[0], p[1]) for p in contours[0].get_points()])
    formes = [Point(c.dxf.center.x, c.dxf.center.y).buffer(c.dxf.radius, 64) for c in msp.query('CIRCLE[layer=="TROUS"]')]
    for e in msp.query('LWPOLYLINE[layer=="TROUS"]'):
        assert e.closed
        formes.append(Polygon([(p[0], p[1]) for p in e.get_points()]))
    bord = min(plaque.exterior.distance(f) for f in formes)
    entre = min(formes[i].distance(formes[j]) for i in range(len(formes)) for j in range(i + 1, len(formes)))
    assert all(plaque.contains(f) for f in formes)
    assert bord >= BORD_MINI, bord
    assert entre >= TROU_TROU_MINI, entre
    b = plaque.bounds
    print(f"Plaque {b[2] - b[0]:.1f} × {b[3] - b[1]:.1f} mm ; {len(formes)} découpes intérieures ;"
          f" matière mini au bord {bord:.1f} mm, entre 2 découpes {entre:.1f} mm")
    print("Calques :", {c: len(msp.query(f'*[layer=="{c}"]')) for c in ("DECOUPE", "TROUS", "GRAVURE")})


def fleche(L, materiau, ep, E, rho, charge_g=350):
    """Flèche au centre, planche simplement posée sur les 2 têtes (cas le plus défavorable), en mm."""
    portee = 2 * X_MONTANT - 70.0          # entre les bords intérieurs des platines
    I = PLANCHE_Y * ep ** 3 / 12
    poids = PLANCHE_X * PLANCHE_Y * ep * rho * 1e-6 * 9.81 / 1000      # N
    w = poids / PLANCHE_X
    f = charge_g / 1000 * 9.81 * portee ** 3 / (48 * E * I) + 5 * w * portee ** 4 / (384 * E * I)
    return f"{materiau} {ep:.0f} mm : {f:.1f} mm ({poids / 9.81 * 1000:.0f} g)"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "top_plate")
    os.makedirs(out, exist_ok=True)
    chemin = os.path.join(out, "planche_haut_bois_ou_plexi.dxf")
    dxf(chemin)
    controle(chemin)
    print("Flèche au centre, planche posée sans encastrement, 350 g de cartes, caméra et alim :")
    for args in [("plexi", 3, 3000, 1190), ("plexi", 5, 3000, 1190), ("plexi", 8, 3000, 1190),
                 ("contreplaqué", 5, 7000, 600), ("MDF", 6, 3500, 750)]:
        print("  ", fleche(PLANCHE_X, *args))
    print(f"Dessous de la planche à {Z_PLANCHE:.0f} mm de la table (inchangé)")


if __name__ == "__main__":
    main()
