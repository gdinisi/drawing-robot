from module.constante import *

def coords_mvmt_vers_cercle(taille_rectangle_rle: tuple, coords_mvmt: list, coords_carre_cercle: list, marge: float = 0.0) -> list:
    """Prend les coordonnées des mouvements dans le rectangle RLE (origine haut-gauche)
    et les traduit dans le carré défini par rapport au centre du cercle, avec une marge (padding).

    Args:
        taille_rectangle_rle (tuple): (largeur, hauteur) du rectangle source.
        coords_mvmt (list): Liste de coordonnées sous forme de tuples ou listes [(x, y), ...].
        coords_carre_cercle (list): Les 4 coins [x, y] du carré par rapport au centre du cercle (y vers le haut).
        marge (float): Valeur du padding pour rétrécir le carré de tous les côtés.

    Returns:
        list: Les coordonnées traduites dans le repère du cercle.
    """
    w_src, h_src = taille_rectangle_rle
    
    # Extraction des limites du carré relatives au centre du cercle (analyse_photo renvoie ses 4 coins)
    xs = [coin[0] for coin in coords_carre_cercle]
    ys = [coin[1] for coin in coords_carre_cercle]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    
    # Application de la MARGE (rétrécissement du carré)
    xmin_m = xmin + marge
    xmax_m = xmax - marge
    ymin_m = ymin + marge
    ymax_m = ymax - marge
    
    # Dimensions de la zone utile après application de la marge
    w_dest = xmax_m - xmin_m
    h_dest = ymax_m - ymin_m
    
    # Même échelle sur les 2 axes et dessin centré : une image non carrée n'est pas déformée
    echelle = min(w_dest / w_src, h_dest / h_src)
    x_depart = xmin_m + (w_dest - echelle * w_src) / 2
    y_depart = ymax_m - (h_dest - echelle * h_src) / 2

    coords_traduit = []
    for pt in coords_mvmt:
        x_src, y_src = pt[0], pt[1]

        # Projection dans le carré réduit du cercle
        x_dest = x_depart + echelle * x_src
        y_dest = y_depart - echelle * y_src  # le haut de l'image RLE (y = 0) va en haut du carré

        coords_traduit.append((x_dest, y_dest,pt[2]))
        
    return coords_traduit

def coords_cercle_vers_reel(coords_cercle:list, position_cercle:tuple):
    coords_traduit = []
    for coords in coords_cercle:
        coords_traduit.append((coords[0]+position_cercle[0],-coords[1]+position_cercle[1],coords[2]))
    return(coords_traduit)

def encoder_coords(list_coords)->str:
    """Format de l'équipe lu par la Mega : <état>:x,y:x,y:<état>:x,y...
    état = 1 stylo levé, 0 stylo baissé, écrit seulement quand il change ; il vaut pour le trajet vers les points suivants.
    En entrée, chaque point est (x, y, stylo) avec stylo = 1 si le trajet vers ce point se fait stylo baissé.
    Les coordonnées de la Pi (x à droite, y vers le bas sur la photo) sont converties dans le repère de la Mega,
    dont les axes sont échangés (constaté le 05/11 : x Mega = vers le bas, y Mega = vers la droite)."""
    morceaux = []
    etat_courant = None
    for x, y, baisse in list_coords:
        etat = 0 if baisse else 1
        if etat != etat_courant:
            morceaux.append(str(etat))
            etat_courant = etat
        if ECHANGER_XY_MEGA:
            x, y = y, x
        morceaux.append(f"{x:.2f},{y:.2f}")
    return ":".join(morceaux)
