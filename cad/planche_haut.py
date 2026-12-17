"""
Livrable du 02/11 : poulies motrices corrigées, têtes de montant et planche du haut.
Les têtes se posent sur le haut des 2 tiges coupées, la planche se visse dessus et porte la Mega, la Pi et la caméra.
Repère et unités de robot_plateau.py. Pour relancer : ../.venv-cad/bin/python planche_haut.py
"""
import math, os
import cadquery as cq
import ezdxf
from robot_plateau import (B, C, V, X_MONTANT, TUBE_D, JEU_TUBE, Z_BOIS, MEGA, PI, CAM_L, CAM_H, CAM_P, CAM_OBJ,
                           COLLIER_L, TROU_M3, R_PAS, POULIE_LARGEUR, poulie_motrice, X_MOTEUR, Y_MOTEUR,
                           Z_COURROIE_BAS, Z_COURROIE_HAUT)

# ---------------------------------------------------------------- PARAMÈTRES
Z_PLANCHE = 447.0         # dessous de la planche : objectif à 42 cm de la table, le cercle de 60 cm tient dans le champ
EP_PLANCHE = 5.0          # épaisseur du bois : À MESURER
PLANCHE_X, PLANCHE_Y = 880.0, 180.0
PLATINE = 70.0            # côté de la partie plate des têtes
EP_PLATINE = 5.0
PROF_MANCHON = 40.0
ENTRAXE_VIS = 25.0        # vis M3 à ±25 du montant
BLOCAGE_DEPUIS_HAUT = 22.0
POS_MEGA = (-160.0, -26.65)   # coin bas gauche de la Mega sur la planche
POS_PI = (55.0, -28.0)        # coin bas gauche de la Pi
TROU_MEGA, TROU_PI = 3.2, 2.75
PASSAGES_CABLES = [(-105.0, 58.0), (-105.0, -58.0), (97.0, 58.0), (97.0, -58.0)]
D_PASSAGE = 25.0
Y_COLLIER = 28.0
FENETRE_PINCE = (CAM_H / 2 + 1.0, CAM_H / 2 + 23.0, -24.0, 24.0)   # la pince de la caméra traverse la planche
FENTE_COLLIER = (2.5, COLLIER_L + 0.5)
MARGE = 5.0


def longueur_tige():
    """Du fond du pied du portique (Z_BOIS + 4) au dessous de la platine."""
    return Z_PLANCHE - EP_PLATINE - (Z_BOIS + 4)


def tete_planche(sx):
    """Manchon sur le haut de la tige + platine sous la planche. À imprimer platine sur le plateau, sans support."""
    ax = sx * X_MONTANT
    r_int = TUBE_D / 2 + JEU_TUBE / 2
    r_ext = r_int + 4
    z_platine = Z_PLANCHE - EP_PLATINE
    s = B(ax - PLATINE / 2, ax + PLATINE / 2, -PLATINE / 2, PLATINE / 2, z_platine, Z_PLANCHE)
    z_bas = z_platine - PROF_MANCHON
    s = s.fuse(C((ax, 0, z_bas), (0, 0, 1), r_ext, PROF_MANCHON + 0.01))
    nervure_y = cq.Wire.makePolygon([V(ax - 3, -PLATINE / 2, z_platine + 0.01), V(ax - 3, PLATINE / 2, z_platine + 0.01),
                                     V(ax - 3, 10, z_bas), V(ax - 3, -10, z_bas), V(ax - 3, -PLATINE / 2, z_platine + 0.01)])
    s = s.fuse(cq.Solid.extrudeLinear(nervure_y, [], V(6, 0, 0)))
    nervure_x = cq.Wire.makePolygon([V(ax - PLATINE / 2, -3, z_platine + 0.01), V(ax + PLATINE / 2, -3, z_platine + 0.01),
                                     V(ax + 10, -3, z_bas), V(ax - 10, -3, z_bas), V(ax - PLATINE / 2, -3, z_platine + 0.01)])
    s = s.fuse(cq.Solid.extrudeLinear(nervure_x, [], V(0, 6, 0)))
    s = s.cut(C((ax, 0, z_bas - 1), (0, 0, 1), r_int, PROF_MANCHON + 1))
    # Vis de blocage M3 dans le plan à 45° : elle évite les 2 nervures
    u = V(math.cos(math.pi / 4), math.sin(math.pi / 4), 0)
    z_vis = z_platine - BLOCAGE_DEPUIS_HAUT
    p = (ax + u.x * (r_ext + 1), u.y * (r_ext + 1), z_vis)
    s = s.cut(C(p, (-u.x, -u.y, 0), 1.4, 6))
    for dx in (-ENTRAXE_VIS, ENTRAXE_VIS):
        for dy in (-ENTRAXE_VIS, ENTRAXE_VIS):
            cx, cy = ax + dx, dy
            s = s.cut(C((cx, cy, z_platine - 1), (0, 0, 1), TROU_M3 / 2, EP_PLATINE + 2))
            hexa = cq.Wire.makePolygon([V(cx + 3.25 * math.cos(k * math.pi / 3), cy + 3.25 * math.sin(k * math.pi / 3), z_platine - 0.01)
                                        for k in range(7)])
            s = s.cut(cq.Solid.extrudeLinear(hexa, [], V(0, 0, 2.5)))    # écrou M3 prisonnier sous la platine
    return s.clean()


def trous_planche():
    """Liste (x, y, diamètre, nom), repère centré sur la planche."""
    trous = []
    for sx in (-1, 1):
        for dx in (-ENTRAXE_VIS, ENTRAXE_VIS):
            for dy in (-ENTRAXE_VIS, ENTRAXE_VIS):
                trous.append((sx * X_MONTANT + dx, dy, TROU_M3, "tete"))
    for hx, hy in MEGA[2]:
        trous.append((POS_MEGA[0] + hx, POS_MEGA[1] + hy, TROU_MEGA, "mega"))
    for hx, hy in PI[2]:
        trous.append((POS_PI[0] + hx, POS_PI[1] + hy, TROU_PI, "pi"))
    for x, y in PASSAGES_CABLES:
        trous.append((x, y, D_PASSAGE, "cables"))
    return trous


def fentes_planche():
    """Rectangles (x0, x1, y0, y1) découpés : fenêtre de la pince et 4 fentes des colliers de la caméra."""
    rects = [FENETRE_PINCE]
    w, h = FENTE_COLLIER
    for sx in (-1, 1):
        for sy in (-1, 1):
            x = sx * (CAM_H / 2 + 3.0)
            y = sy * Y_COLLIER
            rects.append((x - w / 2, x + w / 2, y - h / 2, y + h / 2))
    return rects


def _rect(msp, x0, x1, y0, y1, calque):
    msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": calque})


def dxf_planche(chemin):
    """Calques : GRAVURE (bleu, en premier) ; TROUS (vert, ensuite) ; DECOUPE (rouge, contour, en dernier)."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.layers.add("DECOUPE", color=1)
    doc.layers.add("TROUS", color=3)
    doc.layers.add("GRAVURE", color=5)
    msp = doc.modelspace()
    ox, oy = PLANCHE_X / 2 + MARGE, PLANCHE_Y / 2 + MARGE
    _rect(msp, ox - PLANCHE_X / 2, ox + PLANCHE_X / 2, oy - PLANCHE_Y / 2, oy + PLANCHE_Y / 2, "DECOUPE")
    for x, y, d, _ in trous_planche():
        msp.add_circle((ox + x, oy + y), d / 2, dxfattribs={"layer": "TROUS"})
    for x0, x1, y0, y1 in fentes_planche():
        _rect(msp, ox + x0, ox + x1, oy + y0, oy + y1, "TROUS")
    gravures = [(POS_MEGA, MEGA, "MEGA"), (POS_PI, PI, "PI")]
    for (px, py), carte, texte in gravures:
        _rect(msp, ox + px, ox + px + carte[0], oy + py, oy + py + carte[1], "GRAVURE")
        msp.add_text(texte, height=8, dxfattribs={"layer": "GRAVURE"}).set_placement((ox + px + 30, oy + py + 22))
    _rect(msp, ox - CAM_H / 2, ox + CAM_H / 2, oy - CAM_L / 2, oy + CAM_L / 2, "GRAVURE")
    msp.add_text("CAMERA DESSOUS", height=5, dxfattribs={"layer": "GRAVURE"}).set_placement((ox - 24, oy + CAM_L / 2 + 3))
    doc.saveas(chemin)


def apercu_planche(chemin):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle
    fig, ax = plt.subplots(figsize=(14, 4))
    ax.add_patch(Rectangle((-PLANCHE_X / 2, -PLANCHE_Y / 2), PLANCHE_X, PLANCHE_Y, fill=False, ec="red", lw=1.5))
    for x, y, d, _ in trous_planche():
        ax.add_patch(Circle((x, y), d / 2, fill=False, ec="green"))
    for x0, x1, y0, y1 in fentes_planche():
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec="green"))
    for (px, py), carte, texte in [(POS_MEGA, MEGA, "Mega + shield"), (POS_PI, PI, "Raspberry Pi")]:
        ax.add_patch(Rectangle((px, py), carte[0], carte[1], fill=False, ec="blue", ls="--"))
        ax.text(px + carte[0] / 2, py + carte[1] / 2, texte, color="blue", ha="center", va="center")
    ax.add_patch(Rectangle((-CAM_H / 2, -CAM_L / 2), CAM_H, CAM_L, fill=False, ec="blue", ls="--"))
    ax.annotate(f"{PLANCHE_X:.0f} x {PLANCHE_Y:.0f} mm", (0, PLANCHE_Y / 2 + 8), ha="center", color="red")
    ax.set_xlim(-460, 460)
    ax.set_ylim(-110, 115)
    ax.set_aspect("equal")
    ax.set_title("Planche du haut, vue de dessus (cotes en mm)")
    fig.tight_layout()
    fig.savefig(chemin, dpi=130)
    plt.close(fig)


def controle_poulie(s, sx, sty, z_courroie):
    """Profondeur et hauteur réelles de la denture, lues sur le solide."""
    ax, ay = sx * X_MOTEUR, sty
    r_ext = R_PAS - 0.254
    # Le fond d'un creux est sur l'axe x de la poulie (i = 0), on descend depuis le diamètre extérieur
    r = r_ext + 0.05
    while r > 4.5 and not s.isInside(V(ax + r, ay, z_courroie), 1e-3):
        r -= 0.01
    fond = r
    centre_haut = next(z / 100 for z in range(int((z_courroie + 2) * 100), int((z_courroie + 8) * 100), 2)
                       if s.isInside(V(ax + 7.0, ay, z / 100), 1e-3))
    centre_bas = next(z / 100 for z in range(int((z_courroie - 2) * 100), int((z_courroie - 8) * 100), -2)
                      if s.isInside(V(ax + 7.0, ay, z / 100), 1e-3))
    return r_ext - fond, centre_haut - centre_bas, s.isValid()


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "top_plate")
    os.makedirs(out, exist_ok=True)
    pieces = {
        "poulie_motrice_basse_droite": (poulie_motrice(1, Y_MOTEUR, Z_COURROIE_BAS), (1, Y_MOTEUR, Z_COURROIE_BAS)),
        "poulie_motrice_haute_gauche": (poulie_motrice(-1, Y_MOTEUR, Z_COURROIE_HAUT), (-1, Y_MOTEUR, Z_COURROIE_HAUT)),
        "tete_planche_gauche": (tete_planche(-1), None),
        "tete_planche_droite": (tete_planche(1), None),
    }
    for nom, (s, ctrl) in pieces.items():
        s.exportStep(os.path.join(out, nom + ".step"))
        b = s.BoundingBox()
        print(f"{nom}: valide={s.isValid()} {b.xlen:.1f} x {b.ylen:.1f} x {b.zlen:.1f} mm, {s.Volume() / 1000:.1f} cm3")
        if ctrl:
            prof, h, ok = controle_poulie(s, *ctrl)
            print(f"  creux depuis le diamètre extérieur {prof:.2f} mm ; hauteur entre rebords {h:.2f} mm (voulu {POULIE_LARGEUR})")
    dxf_planche(os.path.join(out, "planche_haut.dxf"))
    apercu_planche(os.path.join(out, "planche_haut_apercu.png"))
    doc = ezdxf.readfile(os.path.join(out, "planche_haut.dxf"))
    print("DXF :", {c: len(doc.modelspace().query(f'*[layer=="{c}"]')) for c in ("DECOUPE", "TROUS", "GRAVURE")})
    print(f"Tiges du portique à couper à {longueur_tige():.0f} mm (plateau de {Z_BOIS:.0f} mm)")
    print(f"Objectif à {Z_PLANCHE - CAM_P - CAM_OBJ:.0f} mm au-dessus de la table")
    # Contrôles géométriques
    for x, y, d, n in trous_planche():
        assert abs(x) + d / 2 < PLANCHE_X / 2 and abs(y) + d / 2 < PLANCHE_Y / 2, (x, y, n)
    entre = Z_COURROIE_HAUT - POULIE_LARGEUR / 2 - 1 - (Z_COURROIE_BAS + 3)
    print(f"Jeu entre le rebord bas de la poulie haute et la courroie basse : {entre:.1f} mm")


if __name__ == "__main__":
    main()
