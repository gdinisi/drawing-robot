"""Module de gestion et de traitement d'images au format RLE pour le tracé de chemins."""

import re
from typing import Dict, List, Tuple, Union
import numpy as np
from PIL import Image, ImageDraw

DEBUG = True
TAILLE_MAX_RLE = 256   # côté maximal accepté (le défi envoie du 64 x 64)
FUSION_MAX_PX = 1.5   # deux traits dont les bouts se touchent (pixels voisins, diagonale comprise) sont fusionnés : pas de levée
EPSILON_RDP = 0.8  # écart maximal accepté par la simplification, en pixels de l'image


def string_to_matrix(rle_string: str) -> tuple:
    """Convertit une chaîne RLE (largeur:hauteur:couleur:n1:n2:...) en matrice binaire, 1 = noir.
    La chaîne est refusée si la taille dépasse TAILLE_MAX_RLE ou si la somme des longueurs s'écarte de plus d'une
    ligne de largeur x hauteur : une chaîne abîmée (mauvaise vitesse de liaison, caractère perdu) est rejetée tout de
    suite au lieu de produire une image énorme. Un petit écart (tour.rle du cours : 1 pixel manquant) est complété."""
    # Comme stoi dans le programme rle du cours : on ignore ce qui n'est ni chiffre ni séparateur ($, #...)
    elements = [int(val) for val in re.sub(r"[^0-9:]", "", rle_string).split(":") if val]
    if len(elements) < 4:
        raise ValueError(f"RLE invalide : {len(elements)} nombres seulement")
    width, height, couleur = elements[0], elements[1], elements[2]
    runs = elements[3:]
    if not (1 <= width <= TAILLE_MAX_RLE and 1 <= height <= TAILLE_MAX_RLE):
        raise ValueError(f"RLE invalide : taille {width} x {height} (maximum {TAILLE_MAX_RLE})")
    if couleur not in (0, 1):
        raise ValueError(f"RLE invalide : première couleur {couleur} (0 ou 1 attendu)")
    ecart = sum(runs) - width * height
    if abs(ecart) > width:   # plus d'une ligne d'écart : chaîne abîmée (un exemple du cours a 1 pixel de moins : toléré)
        raise ValueError(f"RLE invalide : {sum(runs)} pixels décrits au lieu de {width} x {height} = {width * height}")

    pixel_list: List[int] = []
    for i, run_length in enumerate(runs):
        pixel_list.extend([couleur ^ (i % 2)] * run_length)
    if ecart:
        print(f"[AVERTISSEMENT RLE] {abs(ecart)} pixel(s) {'en trop' if ecart > 0 else 'manquant(s)'}, image complétée en blanc")
        pixel_list = (pixel_list + [0] * width * height)[: width * height]
    matrix = [pixel_list[i : i + width] for i in range(0, width * height, width)]
    return (width,height),matrix

def remove_inner_fill(matrix: Union[List[List[int]], np.ndarray]) -> np.ndarray:
    """Détecte et retire les contours internes pleins pour ne garder que les lignes."""
    height = len(matrix)
    width = len(matrix[0])
    filtered_matrix = np.copy(matrix)

    for i in range(height):
        for j in range(width):
            neighbor_sum = 0
            if i > 0:
                neighbor_sum += matrix[i - 1][j]
            if i < (height - 1):
                neighbor_sum += matrix[i + 1][j]
            if j > 0:
                neighbor_sum += matrix[i][j - 1]
            if j < (width - 1):
                neighbor_sum += matrix[i][j + 1]
            if neighbor_sum == 4:
                filtered_matrix[i][j] = 0

    return filtered_matrix

def display_matrix(matrix: Union[List[List[int]], np.ndarray]) -> None:
    """Affiche graphiquement la matrice binaire sous forme d'image."""
    pixels = (1 - np.array(matrix, dtype=np.uint8)) * 255
    image = Image.fromarray(pixels)
    image.show()

def debug_visualize_path(matrix: Union[List[List[int]], np.ndarray], coordinates_path: List[Tuple[int, int, int]]) -> None:
    """Affiche graphiquement la matrice et superpose le tracé calculé pour le débogage (Rouge = Tracé, Bleu = Déplacement)."""
    # Conversion de la matrice en image RGB pour permettre l'affichage en couleur
    pixels = (1 - np.array(matrix, dtype=np.uint8)) * 255
    base_image = Image.fromarray(pixels).convert("RGB")
    draw = ImageDraw.Draw(base_image)

    if coordinates_path:
        prev_x, prev_y = coordinates_path[0][0], coordinates_path[0][1]
        for coord in coordinates_path[1:]:
            x, y, pen_state = coord
            # Inversion des axes si nécessaire selon le repère (ici x=colonne, y=ligne)
            if pen_state == 1:
                # Stylo baissé : Ligne rouge
                draw.line([(prev_y, prev_x), (y, x)], fill="red", width=1)
            else:
                # Stylo levé / saut : Ligne bleue discontinue ou fine
                draw.line([(prev_y, prev_x), (y, x)], fill="blue", width=1)
            prev_x, prev_y = x, y

    base_image.show()

def test_neighbors(
    neighbor_order: List[int],
    current_pixel: Tuple[int, int],
    matrix: Union[List[List[int]], np.ndarray],
    visited_pixels: Dict[Tuple[int, int], int],
) -> Tuple[int, Union[Tuple[int, int], int]]:
    """Teste les voisins selon l'ordre de la liste et renvoie le mouvement et le nouveau pixel."""
    movement_direction = 0
    next_pixel: Union[Tuple[int, int], int] = 0
    row_idx, col_idx = current_pixel
    width = len(matrix[0])
    height = len(matrix)
    index = 0

    while movement_direction == 0 and index < len(neighbor_order):
        direction = neighbor_order[index]
        if direction == 1 and col_idx < width - 1:
            if matrix[row_idx][col_idx + 1] == 1 and visited_pixels[(row_idx, col_idx + 1)] == 0:
                movement_direction = 1
                next_pixel = (row_idx, col_idx + 1)
        elif direction == 2 and row_idx < height - 1:
            if matrix[row_idx + 1][col_idx] == 1 and visited_pixels[(row_idx + 1, col_idx)] == 0:
                movement_direction = 2
                next_pixel = (row_idx + 1, col_idx)
        elif direction == 3 and col_idx > 0:
            if matrix[row_idx][col_idx - 1] == 1 and visited_pixels[(row_idx, col_idx - 1)] == 0:
                movement_direction = 3
                next_pixel = (row_idx, col_idx - 1)
        elif direction == 4 and row_idx > 0:
            if matrix[row_idx - 1][col_idx] == 1 and visited_pixels[(row_idx - 1, col_idx)] == 0:
                movement_direction = 4
                next_pixel = (row_idx - 1, col_idx)
        elif direction == 5 and row_idx > 0 and col_idx > 0:
            if matrix[row_idx - 1][col_idx - 1] == 1 and visited_pixels[(row_idx - 1, col_idx - 1)] == 0:
                movement_direction = 5
                next_pixel = (row_idx - 1, col_idx - 1)
        elif direction == 6 and row_idx > 0 and col_idx < width - 1:
            if matrix[row_idx - 1][col_idx + 1] == 1 and visited_pixels[(row_idx - 1, col_idx + 1)] == 0:
                movement_direction = 6
                next_pixel = (row_idx - 1, col_idx + 1)
        elif direction == 7 and row_idx < height - 1 and col_idx < width - 1:
            if matrix[row_idx + 1][col_idx + 1] == 1 and visited_pixels[(row_idx + 1, col_idx + 1)] == 0:
                movement_direction = 7
                next_pixel = (row_idx + 1, col_idx + 1)
        elif direction == 8 and row_idx < height - 1 and col_idx > 0:
            if matrix[row_idx + 1][col_idx - 1] == 1 and visited_pixels[(row_idx + 1, col_idx - 1)] == 0:
                movement_direction = 8
                next_pixel = (row_idx + 1, col_idx - 1)
        index += 1

    return movement_direction, next_pixel


def find_black_neighbor(
    current_pixel: Tuple[int, int],
    matrix: Union[List[List[int]], np.ndarray],
    visited_pixels: Dict[Tuple[int, int], int],
) -> Tuple[int, Union[Tuple[int, int], int]]:
    """Détermine les voisins valides en fonction de la position du pixel dans la matrice."""
    row_idx, col_idx = current_pixel
    height = len(matrix)
    width = len(matrix[0])

    if row_idx == 0:
        if col_idx == 0:
            return test_neighbors([1, 2, 7], current_pixel, matrix, visited_pixels)
        elif col_idx == width - 1:
            return test_neighbors([2, 3, 8], current_pixel, matrix, visited_pixels)
        else:
            return test_neighbors([1, 2, 3, 7, 8], current_pixel, matrix, visited_pixels)
    elif row_idx == height - 1:
        if col_idx == 0:
            return test_neighbors([1, 4, 6], current_pixel, matrix, visited_pixels)
        elif col_idx == width - 1:
            return test_neighbors([3, 4, 5], current_pixel, matrix, visited_pixels)
        else:
            return test_neighbors([1, 3, 4, 5, 6], current_pixel, matrix, visited_pixels)
    elif col_idx == 0:
        return test_neighbors([1, 2, 4, 6, 7], current_pixel, matrix, visited_pixels)
    elif col_idx == width - 1:
        return test_neighbors([2, 3, 4, 5, 8], current_pixel, matrix, visited_pixels)
    else:
        return test_neighbors([1, 2, 3, 4, 5, 6, 7, 8], current_pixel, matrix, visited_pixels)


def raccorder(stroke: List[Tuple[int, int]], matrix: Union[List[List[int]], np.ndarray]) -> List[Tuple[int, int]]:
    """Prolonge le trait jusqu'au pixel noir déjà tracé qui touche sa fin, puis son début, pour ne pas laisser de trou."""
    height = len(matrix)
    width = len(matrix[0])

    def voisin(pixel, exclus):
        x, y = pixel
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height and matrix[ny][nx] == 1 and (nx, ny) not in exclus:
                return (nx, ny)
        return None

    fin = voisin(stroke[-1], stroke[-2:])
    debut = voisin(stroke[0], stroke[:2])
    if fin is not None:
        stroke = stroke + [fin]
    if debut is not None and len(stroke) > 1:
        stroke = [debut] + stroke
    return stroke


def trace_strokes(matrix: Union[List[List[int]], np.ndarray]) -> List[List[Tuple[int, int]]]:
    """Découpe la matrice en traits continus, chaque trait étant une liste de pixels (X, Y)."""
    height = len(matrix)
    width = len(matrix[0])
    visited_pixels: Dict[Tuple[int, int], int] = {(i, j): 0 for i in range(height) for j in range(width)}
    strokes: List[List[Tuple[int, int]]] = []

    for i in range(height):
        for j in range(width):
            if matrix[i][j] == 1 and visited_pixels[(i, j)] == 0:
                visited_pixels[(i, j)] = 1
                stroke = [(j, i)]
                movement_direction, next_pixel = find_black_neighbor((i, j), matrix, visited_pixels)
                while movement_direction != 0:
                    visited_pixels[next_pixel] = 1
                    stroke.append((next_pixel[1], next_pixel[0]))
                    movement_direction, next_pixel = find_black_neighbor(next_pixel, matrix, visited_pixels)
                stroke = raccorder(stroke, matrix)
                strokes.append(stroke)

    return strokes


def ordonner_traits(strokes: List[List[Tuple[int, int]]], depart=(0, 0)) -> List[List[Tuple[int, int]]]:
    """Réduit les levées de stylo et les trajets à vide : prend à chaque fois le trait dont un bout est le plus proche
    du stylo (les deux sens sont permis ; un contour fermé commence au point le plus proche), puis fusionne les traits
    qui se touchent (bouts à moins de FUSION_MAX_PX pixels) pour que le stylo reste baissé."""
    def distance(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

    restants = [list(t) for t in strokes if t]
    ordre: List[List[Tuple[int, int]]] = []
    position = depart
    while restants:
        meilleur, cle = None, None
        for i, trait in enumerate(restants):
            ferme = len(trait) > 2 and distance(trait[0], trait[-1]) <= FUSION_MAX_PX
            if ferme:                                   # contour fermé : on peut commencer n'importe où
                j = min(range(len(trait)), key=lambda k: distance(position, trait[k]))
                choix = (distance(position, trait[j]), i, "boucle", j)
            else:
                d_debut, d_fin = distance(position, trait[0]), distance(position, trait[-1])
                choix = (d_debut, i, "endroit", 0) if d_debut <= d_fin else (d_fin, i, "envers", 0)
            if cle is None or choix[0] < cle:
                meilleur, cle = choix, choix[0]
        _, i, sens, j = meilleur
        trait = restants.pop(i)
        if sens == "envers":
            trait = trait[::-1]
        elif sens == "boucle":
            trait = trait[j:] + trait[:j] + [trait[j]]       # tour complet, retour au point de départ
        if ordre and distance(ordre[-1][-1], trait[0]) <= FUSION_MAX_PX:
            ordre[-1].extend(trait)                         # les traits se touchent : stylo baissé
        else:
            ordre.append(trait)
        position = ordre[-1][-1]
    return ordre


def strokes_to_coordinates(strokes: List[List[Tuple[int, int]]]) -> List[Tuple[int, int, int]]:
    """Convertit les traits en coordonnées (X, Y, stylo), le stylo valant pour le trajet vers le point :
    stylo levé vers le début du trait, puis baissé jusqu'à sa fin, en ne gardant que les changements de direction."""
    coordinates_path: List[Tuple[int, int, int]] = []
    for stroke in strokes:
        coordinates_path.append((stroke[0][0], stroke[0][1], 0))
        if len(stroke) == 1:
            coordinates_path.append((stroke[0][0], stroke[0][1], 1))  # pixel isolé : un point
        for k in range(1, len(stroke)):
            is_last = k == len(stroke) - 1
            if is_last or (stroke[k][0] - stroke[k - 1][0], stroke[k][1] - stroke[k - 1][1]) != (
                stroke[k + 1][0] - stroke[k][0],
                stroke[k + 1][1] - stroke[k][1],
            ):
                coordinates_path.append((stroke[k][0], stroke[k][1], 1))
    return coordinates_path

def afficher_coordonnees_gradient(coordonnees):
    import matplotlib.pyplot as plt   # import lent sur la Pi : seulement pour le débogage
    """
    Affiche une liste de coordonnées (x, y) avec un gradient de couleur 
    du noir au blanc selon l'ordre des points, avec l'axe Y inversé pour correspondre à l'image.
    """
    if not coordonnees:
        print("La liste de coordonnées est vide.")
        return

    # Séparation des coordonnées X et Y
    x_vals = [pt[0] for pt in coordonnees]
    y_vals = [pt[1] for pt in coordonnees]
    
    n = len(coordonnees)
    intensites = np.linspace(0.1, 1.0, n)
    
    plt.figure(figsize=(8, 6))
    
    scatter = plt.scatter(x_vals, y_vals, c=intensites, cmap='gray', s=60, edgecolors='black', linewidth=0.5)
    
    # Optionnel : relier les points par une ligne pour voir le tracé
    plt.plot(x_vals, y_vals, color='gray', linestyle='--', alpha=0.4, zorder=0)
    
    # Ajout d'une barre de couleur indicative
    cbar = plt.colorbar(scatter)
    cbar.set_label('Progression du tracé (Noir -> Blanc)')
    
    plt.title("Affichage des coordonnées redressé (Repère Image)")
    plt.xlabel("Axe X")
    plt.ylabel("Axe Y")
    
    # --- CORRECTION : Inversion de l'axe Y pour remettre l'image à l'endroit ---
    plt.gca().invert_yaxis()
    
    plt.grid(True, linestyle=':', alpha=0.6)
    plt.show()

def image_vers_rle(chemin_image):
    """Convertit une image en chaîne RLE au format du cours : largeur:hauteur:couleur:n1:n2:...
    (couleur du premier pixel, 1 = noir, 0 = blanc ; pixel noir = gris < 128)."""
    img = Image.open(chemin_image).convert('L')
    width, height = img.size
    pixels = [1 if p < 128 else 0 for p in img.getdata()]
    runs = []
    current_color, current_count = pixels[0], 0
    for pixel in pixels:
        if pixel == current_color:
            current_count += 1
        else:
            runs.append(str(current_count))
            current_color, current_count = pixel, 1
    runs.append(str(current_count))
    return f"{width}:{height}:{pixels[0]}:" + ":".join(runs)

def gestion_rle(string_rle):
    taille,matrix = string_to_matrix(string_rle)
    matrix_cleaned = remove_inner_fill(matrix)
    traits = ordonner_traits(trace_strokes(matrix_cleaned))
    # Simplification de Ramer-Douglas-Peucker, trait par trait : les escaliers de pixels
    # deviennent des segments droits, ce qui réduit beaucoup le nombre de points envoyés à la Mega.
    traits = [rdp_simplify(trait, EPSILON_RDP) if len(trait) >= 3 else trait for trait in traits]
    return taille,strokes_to_coordinates(traits)

def rdp_simplify(points, epsilon):
    """Algorithme de Ramer-Douglas-Peucker pour une liste de points (x, y)."""
    if len(points) < 3:
        return points
    
    start = np.array(points[0])
    end = np.array(points[-1])
    line_vec = end - start
    line_len = np.linalg.norm(line_vec)
    
    dmax = 0.0
    index = 0
    
    for i in range(1, len(points) - 1):
        p = np.array(points[i])
        if line_len == 0:
            dist = np.linalg.norm(p - start)
        else:
            cross_val = np.abs((end[0] - start[0]) * (start[1] - p[1]) - (start[0] - p[0]) * (end[1] - start[1]))
            dist = cross_val / line_len
            
        if dist > dmax:
            index = i
            dmax = dist
            
    if dmax > epsilon:
        rec1 = rdp_simplify(points[:index + 1], epsilon)
        rec2 = rdp_simplify(points[index:], epsilon)
        return rec1[:-1] + rec2
    else:
        return [points[0], points[-1]]


if __name__ == "__main__":
    # Essai : python3 module/gestion_RLE.py [image.png]  (par défaut examples/horses.png)
    import os, sys
    defaut = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "horses.png")
    string_rle = image_vers_rle(sys.argv[1] if len(sys.argv) > 1 else defaut)
    taille, path_coords = gestion_rle(string_rle)
    print(f"Nombre de points après simplification : {len(path_coords)}")
    afficher_coordonnees_gradient(path_coords)
