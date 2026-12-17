// Robot dessinateur CoreXY : reçoit des images RLE en continu sur Serial1, les renvoie sur Serial2,
// puis reçoit et dessine les coordonnées correspondantes depuis Serial2.
// Commande haute (jacobienne) sur l'Arduino, commande basse interne des Dynamixel XL330.
// Déroulé : image RLE sur Serial1 -> renvoi à la Pi sur Serial2 -> points reçus de la Pi -> bouton -> dessin -> retour à l'origine.
// Origine = position du stylo à la mise sous tension : toujours démarrer au même coin, en dehors de la zone de 60 cm.

#include <DynamixelShield.h>
#include <EEPROM.h>

using namespace ControlTableItem;

DynamixelShield dxl;

// ----- Ports Série -----
#define SERIAL_RLE_IN   Serial1  // Réception RLE initial
#define SERIAL_RLE_OUT  Serial2  // Renvoi RLE et réception des coordonnées
const long BAUD_RLE = 115200;     // programme rle du cours ; À CONFIRMER avec le câble du jury
const long BAUD_PI = 115200;
const unsigned long ATTENTE_PI_MS = 60000;   // photo + analyse sur la Pi
const long RLE_MIN_OCTETS = 7;               // plus petite image possible : 1:1:0:1

// ----- Moteurs -----
const uint8_t ID_1 = 2;          // moteur en bas à gauche (theta_1)
const uint8_t ID_2 = 1;          // moteur en bas à droite (theta_2), À VÉRIFIER
const uint8_t ID_STYLO = 3;      // moteur du stylo
const int SENS_1 = 1;            // mettre -1 si le moteur 1 tourne dans le mauvais sens
const int SENS_2 = 1;            // mettre -1 si le moteur 2 tourne dans le mauvais sens
const float TICKS_PAR_RAD = 4096.0 / (2.0 * PI);   // XL330 : 4096 pas par tour

// ----- Stylo (pignon-crémaillère, sens + = vers le BAS, constaté le 05/11) -----
// (Ancien réglage, plus utilisé depuis le 05/11 : au démarrage, la position actuelle du stylo est prise comme position
// haute, et tools/reglage.sh sert à ajuster le stylo.) Position du moteur où le stylo touchait la feuille.
// La position lue après une coupure de courant peut avoir 4096 pas d'écart (un tour) : on prend la copie
// de STYLO_CONTACT la plus proche de la position actuelle (la course du stylo fait moins d'un demi-tour).
const float STYLO_CONTACT = 25;                // pas : le stylo touche la feuille
const float STYLO_LEVEE = 400;                 // levée (sens - = vers le haut)
// Stylo baissé (depuis le 06/11) : commande en FORCE pure, sans aucune consigne de position. Le moteur passe en
// mode courant (OP_CURRENT) : il applique un courant fixe vers le bas (descente, puis maintien), donc une force fixe,
// quelle que soit la hauteur du sol ; c'est la feuille qui arrête le stylo, même si le sol n'est pas plat.
// Stylo levé : retour en mode position limitée en courant (OP_CURRENT_BASED_POSITION) pour tenir la position haute.
// Changer de mode impose de couper le couple du stylo quelques millisecondes (registre en EEPROM du moteur).
const float COURANT_STYLO_MA = 300;            // pour lever le stylo (frottement de la crémaillère + gravité)
// Levée : STYLO_HAUT_EN_PLUS pas au-dessus de la position du stylo à l'allumage (pignon 20 dents module 1 :
// 1 mm = 65 pas). Si une butée l'arrête avant, la consigne est ramenée là où il s'est arrêté (pas de forçage).
const float STYLO_HAUT_EN_PLUS = 130;          // 2 mm (réglage du 06/11)
bool styloSurleve = false;                     // le stylo est à la levée haute (allumage : pas encore)
// Descente : force de descente jusqu'à ce que la feuille arrête le stylo (position immobile), puis maintien.
const unsigned long DESCENTE_MAX_MS = 2500;    // sécurité : maintien au bout de ce temps, même sans contact
const float DESCENTE_MIN_PAS = 20;             // le stylo doit avoir bougé (0,3 mm) avant qu'un arrêt compte
const float IMMOBILE_PAS = 2;                  // écart entre deux lectures (20 ms) considéré comme immobile
// Forces du stylo baissé, réglables en direct depuis la Pi (tools/appui.sh) et gardées en EEPROM :
// descente jusqu'à la feuille, puis maintien (pression sur la feuille). 100, 60 puis 35 mA jugés trop forts le 05/11.
const int COURANT_DESCENTE_DEFAUT = 160;
const int COURANT_APPUI_DEFAUT = 20;
int courantDescente = COURANT_DESCENTE_DEFAUT;  // mA
int courantAppui = COURANT_APPUI_DEFAUT;        // mA
// Descente en deux temps (06/11, nouveau stylo qui colle au départ) : courantDescente seulement pour décoller le
// stylo (jusqu'à DESCENTE_MIN_PAS parcourus), puis courantApproche jusqu'à la feuille : c'est lui qui fixe la
// pression au moment du contact. Réglable avec ~/appui.sh <maintien> <départ> <approche>.
const int COURANT_APPROCHE_DEFAUT = 20;
int courantApproche = COURANT_APPROCHE_DEFAUT;  // mA
const int ADRESSE_EEPROM = 0;                   // 4 entiers : signature, appui, descente, approche
const int SIGNATURE_EEPROM = 0x5A17;
float stylo_contact_mesure = 0;                // angle où la feuille a arrêté le stylo (dernière levée)
const unsigned long ATTENTE_STYLO_MS = 300;   // temps pour lever ou baisser le stylo
float stylo_ref = 0;                           // copie de STYLO_CONTACT utilisée
bool styloBaisse = true;                       // force le premier lever au démarrage

// ----- Robot -----
const float R = 0.637;           // rayon primitif de la poulie GT2 20 dents (cm)

// ----- Dessin -----
const float V_DESSIN = 4.0;      // vitesse stylo baissé (cm/s) : 3 choisi par l'équipe le 05/11 (2 avant)
const float V_VIDE = 8.0;        // vitesse stylo levé (cm/s), plafonnée selon la direction par OMEGA_MAX_VIDE (5,3 en X/Y, 3,8 en diagonale)
const float OMEGA_MAX_VIDE = 80 * 2 * PI / 60;   // 80 tr/min par moteur (rad/s) : M288 vers 100 tr/min à vide, 20 % de marge
const float ACCEL_VIDE = 20.0;   // accélération stylo levé (cm/s²) : 5,3 cm/s atteints en 0,27 s
const float TOLERANCE = 0.05;    // écart accepté en fin de déplacement (cm)
const float ACCEL = 10.0;        // accélération et décélération du profil trapézoïdal (cm/s²) :
                                 // 2 cm/s atteints en 0,2 s et 2 mm, 3,5 cm/s en 0,35 s et 6 mm

// ----- Commande haute -----
const float ATTENTE_FIN_S = 0.5; // temps laissé aux moteurs pour finir d'atteindre un point (s)
const unsigned long TE_MS = 30;  // période d'échantillonnage (ms)

// ----- Sécurités -----
const float ECART_MAX = 2.0;            // cm entre consigne et position mesurée : au-delà, arrêt d'urgence
const int NB_ECARTS_ARRET = 5;          // cycles consécutifs au-delà d'ECART_MAX
const int NB_ECHECS_LECTURE_ARRET = 10; // lectures de position ratées d'affilée
const int JOURNAL_TOUS_LES = 10;        // une ligne de journal tous les 10 cycles (0,3 s)
bool arretUrgence = false;
float derniere_pos1, derniere_pos2;     // dernières positions lues correctement

// ----- Structure pour les mouvements reçus -----
const int MAX_MOVEMENTS = 800;
struct Movement {
  uint8_t etatStylo; // 1 pour baissé, 0 pour levé
  int16_t x;         // centièmes de cm
  int16_t y;
};
Movement movements[MAX_MOVEMENTS];

// Profil de vitesse trapézoïdal d'un déplacement (voir calculerProfil)
struct Profil {
  float L, vmax, ta, tc, T, A;
};
int nbMovements = 0;

// ----- Variables de la commande -----
float pos0_1, pos0_2;            // positions brutes au démarrage (= origine)
float theta_d1 = 0;              // consignes d'angle (rad, depuis l'origine)
float theta_d2 = 0;
float x_cible = 0;               // point atteint à la fin du dernier déplacement (cm)
float y_cible = 0;

// ----- DEBUG -----
const int ID_TONE = 48;

// ----- Bouton de démarrage -----
// L'image est reçue et traitée (photo, analyse, tracé) dès son arrivée ; le dessin ne part qu'à l'appui du bouton.
// L'état au repos est lu au démarrage : le bouton peut être câblé vers GND ou vers 5 V (ne pas appuyer à l'allumage).
const bool UTILISER_BOUTON = true;
const int PIN_BOUTON = 45;
const unsigned long ANTI_REBOND_MS = 50;
int bouton_repos = HIGH;

// ===================== Transfert RLE et Réception Coordonnées =====================

void echangerDonnees() {
  while (SERIAL_RLE_OUT.available()) SERIAL_RLE_OUT.read();   // réponse tardive d'une image précédente

  // 1) Renvoi de la chaîne RLE au fil de l'eau, sans la garder en mémoire (jusqu'à 8 Ko pour du 64 x 64)
  long nbOctets = 0;
  unsigned long dernierOctet = millis();
  while (millis() - dernierOctet < 1000) {
    if (!SERIAL_RLE_IN.available()) continue;
    char c = SERIAL_RLE_IN.read();
    dernierOctet = millis();
    if (c == '\n') break;
    if (c == '\r') continue;
    SERIAL_RLE_OUT.write(c);
    nbOctets++;
  }
  SERIAL_RLE_OUT.write('\n');

  nbMovements = 0;
  if (nbOctets < RLE_MIN_OCTETS) return;   // parasite sur le câble, ce n'est pas une image

  attendreCoordonnees();
}

// Attente de la ligne de coordonnées de la Pi (ligne vide = la Pi abandonne), puis lecture
void attendreCoordonnees() {
  nbMovements = 0;
  unsigned long debutAttente = millis();
  while (!SERIAL_RLE_OUT.available()) {
    if (millis() - debutAttente > ATTENTE_PI_MS) return;
  }
  lireCoordonnees();
}

// Dessine les mouvements reçus puis revient à l'origine ; avecBouton = attendre l'appui avant de partir
// Les 3 moteurs ont-ils leur couple ? Sinon leur alimentation a été coupée après le démarrage de la Mega :
// leurs positions sont reparties de zéro, l'origine est perdue, il faut redémarrer la Mega (chariot à l'origine).
bool moteursPrets() {
  const uint8_t ids[] = {ID_1, ID_2, ID_STYLO};
  for (int i = 0; i < 3; i++) {
    int32_t couple = dxl.readControlTableItem(TORQUE_ENABLE, ids[i]);
    if (dxl.getLastLibErrCode() != DXL_LIB_OK || couple != 1) {
      SERIAL_RLE_OUT.print("# REFUS moteurs sans couple (id");
      SERIAL_RLE_OUT.print(ids[i]);
      SERIAL_RLE_OUT.println(") : alim des moteurs coupee ? remettre le chariot a l'origine et redemarrer l'Arduino");
      for (int k = 0; k < 3; k++) { tone(ID_TONE, 110, 300); delay(450); }
      return false;
    }
  }
  return true;
}

void executer(bool avecBouton) {
  if (nbMovements > 0 && arretUrgence) {
    // après un arrêt d'urgence, l'origine n'est plus sûre : il faut redémarrer la Mega (chariot à l'origine)
    SERIAL_RLE_OUT.println("# BLOQUE apres arret d'urgence : remettre le chariot a l'origine et redemarrer");
    tone(ID_TONE, 110, 800);
  } else if (nbMovements > 0) {
    if (!moteursPrets()) return;
    tone(ID_TONE, 880, 200);
    if (avecBouton) attendreBouton();
    if (avecBouton && !moteursPrets()) return;   // l'alim a pu être coupée pendant l'attente du bouton
    dessinerMouvements();   // Exécute les mouvements reçus
    stylo(false);
    if (!arretUrgence) allerA(0, 0, vitesseVide(-x_cible, -y_cible), ACCEL_VIDE);   // Retour au point de départ (pas après un arrêt d'urgence)
    rapportMoteurs("fin");
  }
}

// Demande venue de la Pi (ligne commençant par « ! ») : « !REGLAGE [secondes] », lancé en SSH par tools/reglage.sh.
// La position actuelle du stylo devient sa position haute (contact = STYLO_LEVEE plus bas) ; puis la Mega renvoie
// « REGLAGE [secondes] » à la Pi comme si le jury l'avait envoyé : la Pi répond par le trajet de réglage (centre du
// cercle stylo levé, stylo en position d'écriture [secondes] pour l'ajuster à la main), exécuté sans bouton, et le
// chariot revient à l'origine. Le nouveau contact sert aux dessins suivants (jusqu'au redémarrage).
void demandePi() {
  char ligne[24];
  byte n = 0;
  unsigned long dernierOctet = millis();
  while (millis() - dernierOctet < 500) {
    if (!SERIAL_RLE_OUT.available()) continue;
    char c = SERIAL_RLE_OUT.read();
    dernierOctet = millis();
    if (c == '\n') break;
    if (c != '\r' && n < sizeof(ligne) - 1) ligne[n++] = c;
  }
  ligne[n] = '\0';
  if (strncmp(ligne, "!APPUI", 6) == 0) {               // « !APPUI <maintien mA> [départ mA] [approche mA] »
    int appui = atoi(ligne + 6);
    char *espace = strchr(ligne + 7, ' ');
    int descente = (espace && atoi(espace) > 0) ? atoi(espace) : courantDescente;   // 0 ou absent : inchangé
    char *espace2 = espace ? strchr(espace + 1, ' ') : NULL;
    int approche = (espace2 && atoi(espace2) > 0) ? atoi(espace2) : courantApproche;
    if (appui >= 5 && appui <= 300 && descente >= 5 && descente <= 300 && approche >= 1 && approche <= 300) {
      courantAppui = appui;
      courantDescente = descente;
      courantApproche = approche;
      int valeurs[4] = {SIGNATURE_EEPROM, courantAppui, courantDescente, courantApproche};
      EEPROM.put(ADRESSE_EEPROM, valeurs);
    }
    SERIAL_RLE_OUT.print("# APPUI maintien=");
    SERIAL_RLE_OUT.print(courantAppui);
    SERIAL_RLE_OUT.print(" mA depart=");
    SERIAL_RLE_OUT.print(courantDescente);
    SERIAL_RLE_OUT.print(" mA approche=");
    SERIAL_RLE_OUT.print(courantApproche);
    SERIAL_RLE_OUT.println(" mA (garde en memoire)");
    return;
  }
  if (strncmp(ligne, "!REGLAGE", 8) != 0) return;
  long secondes = (n > 9) ? atol(ligne + 9) : 10;
  if (secondes < 1 || secondes > 80) secondes = 10;

  if (!moteursPrets()) { SERIAL_RLE_OUT.println("# REGLAGE impossible : moteurs sans couple"); return; }
  float position;
  if (!lirePosition(ID_STYLO, position)) { SERIAL_RLE_OUT.println("# REGLAGE impossible : moteur du stylo muet"); return; }
  stylo_ref = position + STYLO_LEVEE + (styloSurleve ? STYLO_HAUT_EN_PLUS : 0);   // position actuelle = stylo levé
  styloBaisse = false;
  SERIAL_RLE_OUT.print("# REGLAGE haut=");
  SERIAL_RLE_OUT.print(position);
  SERIAL_RLE_OUT.print(" contact=");
  SERIAL_RLE_OUT.println(stylo_ref);
  SERIAL_RLE_OUT.print("REGLAGE ");                      // la Pi calcule le trajet de réglage
  SERIAL_RLE_OUT.println(secondes);
  attendreCoordonnees();
  executer(false);
  delay(100);
  while (SERIAL_RLE_OUT.available()) SERIAL_RLE_OUT.read();   // demandes en double (renvoyées pendant le démarrage) : ignorées
}

int16_t versCentiemes(float cm) {
  return (int16_t)(cm * 100.0 + (cm < 0 ? -0.5 : 0.5));
}

// Lit la ligne de la Pi caractère par caractère, sans la garder en mémoire. Format de l'équipe :
//   <état>:x,y:x,y:...:<état>:x,y:...   état = 1 stylo levé, 0 stylo baissé, écrit seulement quand il change ;
//   il vaut pour le trajet vers chacun des points qui le suivent. Stylo levé tant qu'aucun état n'est donné.
const int ETAT_LEVE = 1;

void lireCoordonnees() {
  char champ[12];
  byte n = 0;
  bool aX = false;          // x déjà lu pour le point en cours
  float x = 0;
  int etat = ETAT_LEVE;

  unsigned long dernierOctet = millis();
  while (millis() - dernierOctet < 1000) {
    if (!SERIAL_RLE_OUT.available()) continue;
    char c = SERIAL_RLE_OUT.read();
    dernierOctet = millis();

    if (c != ':' && c != ',' && c != '\n') {
      if (c != '\r' && c != ' ' && n < sizeof(champ) - 1) champ[n++] = c;
      continue;
    }

    champ[n] = '\0';
    if (c == ',') {
      x = atof(champ);
      aX = true;
    } else if (aX) {                       // fin d'un point x,y
      if (nbMovements < MAX_MOVEMENTS) {
        movements[nbMovements].etatStylo = (etat == ETAT_LEVE) ? 0 : 1;   // 1 = baissé dans movements
        movements[nbMovements].x = versCentiemes(x);
        movements[nbMovements].y = versCentiemes(atof(champ));
        nbMovements++;
      }
      aX = false;
    } else if (n > 0) {                    // champ sans virgule : changement d'état du stylo
      etat = atoi(champ);
    }
    n = 0;
    if (c == '\n') return;
  }
}


// ===================== Commande haute =====================

// Lecture de position : la bibliothèque renvoie 0 si la lecture échoue, il faut le détecter
bool lirePosition(uint8_t id, float &pos) {
  float p = dxl.getPresentPosition(id);
  if (dxl.getLastLibErrCode() != DXL_LIB_OK) return false;
  pos = p;
  return true;
}

// Immobilise le chariot là où il est, lève le stylo et prévient la Pi
void arreter(const char* raison, float x, float y, float x_d, float y_d) {
  arretUrgence = true;
  dxl.setGoalPosition(ID_1, derniere_pos1);
  dxl.setGoalPosition(ID_2, derniere_pos2);
  if (styloBaisse) stylo(false);                          // quitte le mode courant et remonte le stylo
  else dxl.setGoalPosition(ID_STYLO, stylo_ref - STYLO_LEVEE - STYLO_HAUT_EN_PLUS);
  SERIAL_RLE_OUT.print("# ARRET ");
  SERIAL_RLE_OUT.print(raison);
  SERIAL_RLE_OUT.print(" x=");
  SERIAL_RLE_OUT.print(x);
  SERIAL_RLE_OUT.print(" y=");
  SERIAL_RLE_OUT.print(y);
  SERIAL_RLE_OUT.print(" consigne=");
  SERIAL_RLE_OUT.print(x_d);
  SERIAL_RLE_OUT.print(",");
  SERIAL_RLE_OUT.println(y_d);
  for (int i = 0; i < 3; i++) { tone(ID_TONE, 110, 400); delay(600); }
}

// Profil de vitesse trapézoïdal sur une longueur L (cm) : accélération ACCEL jusqu'à v, palier, décélération.
// Si le trajet est trop court pour atteindre v, le profil est triangulaire (vitesse max sqrt(L·ACCEL)).
// Donne, à l'instant t, la distance parcourue s et la vitesse ds ; renvoie la durée totale T.
Profil calculerProfil(float L, float v, float A) {
  Profil p;
  p.A = A;
  p.L = L;
  p.vmax = v;
  p.ta = v / p.A;                       // durée de l'accélération
  if (L < v * p.ta) {                     // triangulaire : pas de palier
    p.vmax = sqrt(L * p.A);
    p.ta = p.vmax / p.A;
    p.tc = 0;
  } else {
    p.tc = (L - v * p.ta) / v;            // durée du palier à vitesse v
  }
  p.T = 2 * p.ta + p.tc;
  return p;
}

void positionProfil(const Profil &p, float t, float &s, float &ds) {
  if (t <= 0) { s = 0; ds = 0; }
  else if (t < p.ta) { s = 0.5 * p.A * t * t; ds = p.A * t; }
  else if (t < p.ta + p.tc) { s = 0.5 * p.A * p.ta * p.ta + p.vmax * (t - p.ta); ds = p.vmax; }
  else if (t < p.T) { float r = p.T - t; s = p.L - 0.5 * p.A * r * r; ds = p.A * r; }
  else { s = p.L; ds = 0; }
}

// Vitesse stylo levé la plus grande que les moteurs suivent dans la direction (dx, dy) : en CoreXY, les moteurs
// tournent à |ux + uy| v / R et |ux - uy| v / R ; en X ou Y pur, 5,3 cm/s ; en diagonale, un seul moteur travaille, 3,8 cm/s.
float vitesseVide(float dx, float dy) {
  float L = sqrt(sq(dx) + sq(dy));
  if (L <= 0) return V_VIDE;
  float facteur = max(fabs(dx + dy), fabs(dx - dy)) / L;   // entre 1 et racine de 2
  return min(V_VIDE, OMEGA_MAX_VIDE * R / facteur);
}

// Va en ligne droite de la position atteinte jusqu'à (xf, yf), avec un profil de vitesse trapézoïdal :
// le chariot part et s'arrête en douceur à chaque point, ce qui évite les dépassements aux changements de direction.
// Renvoie false en cas d'arrêt d'urgence.
bool allerA(float xf, float yf, float v, float accel) {
  float xi = x_cible;
  float yi = y_cible;
  float L = sqrt(sq(xf - xi) + sq(yf - yi));
  float ux = L > 0 ? (xf - xi) / L : 0;    // direction du trajet
  float uy = L > 0 ? (yf - yi) / L : 0;
  Profil profil = calculerProfil(L, v, accel);
  float T = profil.T;                      // durée du trajet (s)

  unsigned long t0 = millis();
  unsigned long tPrec = t0;
  int nbEcarts = 0;
  int nbEchecs = 0;
  int cycle = 0;

  while (true) {
    unsigned long maintenant = millis();
    if (maintenant - tPrec < TE_MS) continue;
    tPrec = maintenant;
    float t = (maintenant - t0) / 1000.0;

    float sp, dsp;
    positionProfil(profil, t, sp, dsp);
    float x_d = xi + ux * sp;
    float y_d = yi + uy * sp;

    // Lecture des 2 moteurs ; une lecture ratée n'est pas prise pour une position
    bool ok1 = lirePosition(ID_1, derniere_pos1);
    bool ok2 = lirePosition(ID_2, derniere_pos2);
    if (!ok1 || !ok2) {
      if (++nbEchecs >= NB_ECHECS_LECTURE_ARRET) {
        arreter("lecture", x_cible, y_cible, x_d, y_d);
        return false;
      }
      continue;
    }
    nbEchecs = 0;

    float theta_1 = SENS_1 * (derniere_pos1 - pos0_1) / TICKS_PAR_RAD;
    float theta_2 = SENS_2 * (derniere_pos2 - pos0_2) / TICKS_PAR_RAD;

    float x = R * 0.5 * (theta_1 + theta_2);
    float y = R * 0.5 * (theta_1 - theta_2);

    if (++cycle % JOURNAL_TOUS_LES == 0) {
      SERIAL_RLE_OUT.print("# s ");
      SERIAL_RLE_OUT.print(x_d);
      SERIAL_RLE_OUT.print(" ");
      SERIAL_RLE_OUT.print(y_d);
      SERIAL_RLE_OUT.print(" ");
      SERIAL_RLE_OUT.print(x);
      SERIAL_RLE_OUT.print(" ");
      SERIAL_RLE_OUT.println(y);
    }

    float ecart = sqrt(sq(x_d - x) + sq(y_d - y));
    nbEcarts = (ecart > ECART_MAX) ? nbEcarts + 1 : 0;
    if (nbEcarts >= NB_ECARTS_ARRET) {
      arreter("suivi", x, y, x_d, y_d);
      return false;
    }

    // Consigne = position du profil, convertie en angles (cinématique inverse du CoreXY) ; les Dynamixel
    // l'asservissent eux-mêmes. Une 2e boucle de correction ici faisait dépasser aux changements de direction.
    theta_d1 = (x_d + y_d) / R;
    theta_d2 = (x_d - y_d) / R;
    dxl.setGoalPosition(ID_1, pos0_1 + SENS_1 * theta_d1 * TICKS_PAR_RAD);
    dxl.setGoalPosition(ID_2, pos0_2 + SENS_2 * theta_d2 * TICKS_PAR_RAD);

    if (t >= T && sqrt(sq(xf - x) + sq(yf - y)) < TOLERANCE) break;
    if (t > T + ATTENTE_FIN_S) break;
  }

  x_cible = xf;
  y_cible = yf;
  return true;
}


// ===================== Dessin =====================


// Position haute du stylo, dans le repère actuel du moteur : la copie (à 4096 pas près) la plus proche de la position
// lue, au cas où le changement de mode ramènerait la position sur un tour. stylo_ref suit le même décalage.
float hautStylo() {
  float haut = stylo_ref - STYLO_LEVEE - STYLO_HAUT_EN_PLUS;
  float position;
  if (lirePosition(ID_STYLO, position)) {
    float decalage = 4096.0 * round((position - haut) / 4096.0);
    stylo_ref += decalage;
    haut += decalage;
  }
  return haut;
}

// Change le mode du moteur du stylo (couple coupé, registre en EEPROM du moteur), relu et réessayé jusqu'à 3 fois.
// Le couple reste coupé en sortie : à l'appelant d'écrire ses consignes puis de le rallumer avec coupleStylo().
bool modeStylo(uint8_t mode) {
  for (int essai = 0; essai < 3; essai++) {
    dxl.torqueOff(ID_STYLO);
    dxl.setOperatingMode(ID_STYLO, mode);
    delay(10);                                                   // le moteur écrit son EEPROM
    if (dxl.readControlTableItem(OPERATING_MODE, ID_STYLO) == mode) return true;
  }
  SERIAL_RLE_OUT.print("# ATTENTION stylo : passage en mode ");
  SERIAL_RLE_OUT.print(mode);
  SERIAL_RLE_OUT.println(" rate");
  return false;
}

void coupleStylo() {
  for (int essai = 0; essai < 3; essai++) {
    dxl.torqueOn(ID_STYLO);
    if (dxl.readControlTableItem(TORQUE_ENABLE, ID_STYLO) == 1) return;
    delay(5);
  }
  SERIAL_RLE_OUT.println("# ATTENTION stylo : couple pas remis");
}

void stylo(bool baisse) {
  if (baisse == styloBaisse) return;
  styloBaisse = baisse;
  if (baisse) {
    // Force pure : mode courant, aucune consigne de position (courant + = vers le bas)
    modeStylo(OP_CURRENT);
    dxl.setGoalCurrent(ID_STYLO, courantDescente, UNIT_MILLI_AMPERE);     // écrit avant le couple : pas d'à-coup
    coupleStylo();
    dxl.setGoalCurrent(ID_STYLO, courantDescente, UNIT_MILLI_AMPERE);     // réécrit : la remise du couple l'efface
    int32_t consigneDescente = dxl.readControlTableItem(GOAL_CURRENT, ID_STYLO);
    styloSurleve = false;
    float depart = dxl.getPresentPosition(ID_STYLO);
    // Descente jusqu'à la feuille : coup de départ (courantDescente) jusqu'à ce que le stylo glisse, puis approche
    // (courantApproche). Arrêt = moins de IMMOBILE_PAS en 100 ms. Un arrêt peut être un recollage en l'air : on
    // redonne alors un coup de départ (60 ms au plus) ; si le stylo repart, l'approche continue, sinon c'est la feuille.
    unsigned long debut = millis();
    int immobile = 0, relances = 0;
    bool contact = false, decolle = false;
    unsigned long decollage = 0;
    float precedent = depart;
    while (millis() - debut < DESCENTE_MAX_MS) {
      delay(decolle ? 20 : 5);                                             // départ surveillé de près
      float p;
      if (!lirePosition(ID_STYLO, p)) continue;
      if (!decolle) {
        if (fabs(p - depart) >= DESCENTE_MIN_PAS) {                        // le stylo glisse : force d'approche
          dxl.setGoalCurrent(ID_STYLO, courantApproche, UNIT_MILLI_AMPERE);
          decolle = true;
          decollage = millis() - debut;
          precedent = p;
          immobile = 0;
        }
        continue;
      }
      if (fabs(p - precedent) > IMMOBILE_PAS) { precedent = p; immobile = 0; continue; }
      if (++immobile < 5) continue;                                        // 5 x 20 ms sans bouger : arrêté
      // arrêté : feuille ou recollage ? petit coup de départ pour voir s'il repart
      dxl.setGoalCurrent(ID_STYLO, courantDescente, UNIT_MILLI_AMPERE);
      bool repart = false;
      unsigned long coup = millis();
      while (millis() - coup < 60) {
        delay(5);
        float q;
        if (lirePosition(ID_STYLO, q) && fabs(q - p) >= 8) { repart = true; precedent = q; break; }
      }
      if (!repart) { contact = true; break; }                              // la feuille l'arrête
      dxl.setGoalCurrent(ID_STYLO, courantApproche, UNIT_MILLI_AMPERE);   // il était en l'air : on continue
      relances++;
      immobile = 0;
    }
    unsigned long duree = millis() - debut;
    dxl.setGoalCurrent(ID_STYLO, courantAppui, UNIT_MILLI_AMPERE);        // puis force de maintien permanente
    if (!contact) SERIAL_RLE_OUT.println("# ATTENTION stylo : pas de contact detecte (descente trop faible ? ~/appui.sh)");
    SERIAL_RLE_OUT.print("# stylo bas depart=");                           // diagnostic (mode 0 = courant)
    SERIAL_RLE_OUT.print(depart);
    SERIAL_RLE_OUT.print(" decolle en ");
    SERIAL_RLE_OUT.print(decolle ? (long)decollage : -1L);
    SERIAL_RLE_OUT.print(" ms, relances=");
    SERIAL_RLE_OUT.print(relances);
    SERIAL_RLE_OUT.print(contact ? ", contact en " : ", sans contact apres ");
    SERIAL_RLE_OUT.print(duree);
    SERIAL_RLE_OUT.print(" ms");
    SERIAL_RLE_OUT.print(" descente lue=");
    SERIAL_RLE_OUT.print(consigneDescente);
    SERIAL_RLE_OUT.print(" mode=");
    SERIAL_RLE_OUT.print(dxl.readControlTableItem(OPERATING_MODE, ID_STYLO));
    SERIAL_RLE_OUT.print(" couple=");
    SERIAL_RLE_OUT.print(dxl.readControlTableItem(TORQUE_ENABLE, ID_STYLO));
    SERIAL_RLE_OUT.print(" consigne=");
    SERIAL_RLE_OUT.print(dxl.readControlTableItem(GOAL_CURRENT, ID_STYLO));
    SERIAL_RLE_OUT.print(" courant=");
    SERIAL_RLE_OUT.print(dxl.readControlTableItem(PRESENT_CURRENT, ID_STYLO));
    SERIAL_RLE_OUT.print(" pos=");
    SERIAL_RLE_OUT.println(dxl.getPresentPosition(ID_STYLO));
    return;
  } else {
    float angle;
    if (lirePosition(ID_STYLO, angle)) stylo_contact_mesure = angle;     // où la feuille a arrêté le stylo
    modeStylo(OP_CURRENT_BASED_POSITION);
    float haut = hautStylo();
    dxl.setGoalCurrent(ID_STYLO, COURANT_STYLO_MA, UNIT_MILLI_AMPERE);
    dxl.setGoalPosition(ID_STYLO, haut);
    coupleStylo();
    dxl.setGoalPosition(ID_STYLO, haut);                                  // position haute normale
    // attente de la montée : arrivé en haut, ou arrêté avant (butée : 3 lectures immobiles), 1 s au plus
    unsigned long debut = millis();
    float atteint = haut, precedent = 1e9;
    int immobile = 0;
    while (millis() - debut < 1000) {
      delay(20);
      float p;
      if (!lirePosition(ID_STYLO, p)) continue;
      atteint = p;
      if (fabs(p - haut) <= 10) break;
      if (millis() - debut >= 100 && fabs(p - precedent) <= IMMOBILE_PAS) { if (++immobile >= 3) break; }
      else immobile = 0;
      precedent = p;
    }
    if (atteint - haut > 30) {                                            // arrêté SOUS la consigne (+ = bas) ; un dépassement vers le haut n'est pas une butée
      dxl.setGoalPosition(ID_STYLO, atteint);                             // butée : on ne force pas contre elle
      SERIAL_RLE_OUT.print("# ATTENTION stylo : leve seulement jusqu'a ");
      SERIAL_RLE_OUT.print(atteint);
      SERIAL_RLE_OUT.print(" (consigne ");
      SERIAL_RLE_OUT.print(haut);
      SERIAL_RLE_OUT.println(")");
    }
    styloSurleve = true;
    return;
  }
}

// Choisit la copie de STYLO_CONTACT la plus proche de la position actuelle, puis lève le stylo
void referenceStylo() {
  // Au démarrage, le stylo ne bouge pas : sa position actuelle est la position haute (le remonter à la main avant
  // d'allumer). La valeur enregistrée STYLO_CONTACT ne sert plus : elle se décale à chaque coupure des moteurs.
  float position;
  while (!lirePosition(ID_STYLO, position)) delay(10);
  stylo_ref = position + STYLO_LEVEE;
  dxl.setGoalCurrent(ID_STYLO, COURANT_STYLO_MA, UNIT_MILLI_AMPERE);
  dxl.setGoalPosition(ID_STYLO, position);
  styloBaisse = false;
  SERIAL_RLE_OUT.print("# stylo haut=");
  SERIAL_RLE_OUT.print(position);
  SERIAL_RLE_OUT.print(" (position au demarrage) contact=");
  SERIAL_RLE_OUT.println(stylo_ref);
}

void attendreBouton() {
  if (!UTILISER_BOUTON) return;
  SERIAL_RLE_OUT.println("# attente du bouton");
  tone(ID_TONE, 660, 100);
  unsigned long dernierBip = millis();
  while (true) {
    if (digitalRead(PIN_BOUTON) != bouton_repos) {
      delay(ANTI_REBOND_MS);
      if (digitalRead(PIN_BOUTON) != bouton_repos) break;   // appui confirmé
    }
    if (millis() - dernierBip > 5000) {                   // rappel discret toutes les 5 s : prêt, en attente
      tone(ID_TONE, 660, 40);
      dernierBip = millis();
    }
  }
  SERIAL_RLE_OUT.println("# bouton appuye, dessin");
}

// État des 3 moteurs pour la Pi (ligne en « # ») : erreur matérielle, couple, position
void rapportMoteurs(const char* quand) {
  const uint8_t ids[] = {ID_1, ID_2, ID_STYLO};
  SERIAL_RLE_OUT.print("# moteurs ");
  SERIAL_RLE_OUT.print(quand);
  if (stylo_contact_mesure != 0) {
    SERIAL_RLE_OUT.print(" | contact stylo mesure=");
    SERIAL_RLE_OUT.print(stylo_contact_mesure);
    SERIAL_RLE_OUT.print(" (prevu ");
    SERIAL_RLE_OUT.print(stylo_ref);
    SERIAL_RLE_OUT.print(")");
  }
  for (int i = 0; i < 3; i++) {
    SERIAL_RLE_OUT.print(" | id");
    SERIAL_RLE_OUT.print(ids[i]);
    SERIAL_RLE_OUT.print(" err=");
    SERIAL_RLE_OUT.print(dxl.readControlTableItem(HARDWARE_ERROR_STATUS, ids[i]));
    SERIAL_RLE_OUT.print(" couple=");
    SERIAL_RLE_OUT.print(dxl.readControlTableItem(TORQUE_ENABLE, ids[i]));
    SERIAL_RLE_OUT.print(" pos=");
    SERIAL_RLE_OUT.print(dxl.getPresentPosition(ids[i]));
  }
  SERIAL_RLE_OUT.println();
}

// Un moteur bloqué (surcharge) se met en erreur et coupe son couple jusqu'à son redémarrage
void effacerErreurs() {
  const uint8_t ids[] = {ID_1, ID_2, ID_STYLO};
  for (int i = 0; i < 3; i++) {
    if (dxl.readControlTableItem(HARDWARE_ERROR_STATUS, ids[i]) != 0) {
      dxl.reboot(ids[i]);
      delay(600);
    }
  }
}

// Sans les 3 moteurs, le robot ne démarre pas : bip grave répété
void verifierMoteurs() {
  const uint8_t ids[] = {ID_1, ID_2, ID_STYLO};
  for (int i = 0; i < 3; i++) {
    while (!dxl.ping(ids[i])) {
      tone(ID_TONE, 110, 300);
      delay(1000);
    }
  }
}

void dessinerMouvements() {
  for (int i = 0; i < nbMovements; i++) {
    bool baisser = (movements[i].etatStylo == 1);
    float x = movements[i].x / 100.0;
    float y = movements[i].y / 100.0;

    float vitesse = baisser ? V_DESSIN : vitesseVide(x - x_cible, y - y_cible);
    float accel = baisser ? ACCEL : ACCEL_VIDE;
    
    stylo(baisser);
    if (!allerA(x, y, vitesse, accel)) return;   // arrêt d'urgence : on ne continue pas
  }
}


// ===================== Programme principal =====================

void setup() {
  int valeurs[4];
  EEPROM.get(ADRESSE_EEPROM, valeurs);
  if (valeurs[0] == SIGNATURE_EEPROM && valeurs[1] >= 5 && valeurs[1] <= 300 && valeurs[2] >= 5 && valeurs[2] <= 300) {
    courantAppui = valeurs[1];
    courantDescente = valeurs[2];
    if (valeurs[3] >= 1 && valeurs[3] <= 300) courantApproche = valeurs[3];   // absent des anciennes sauvegardes
  }
  SERIAL_RLE_IN.begin(BAUD_RLE);
  SERIAL_RLE_OUT.begin(BAUD_PI);
  pinMode(PIN_BOUTON, INPUT_PULLUP);
  delay(20);
  bouton_repos = digitalRead(PIN_BOUTON);   // état au repos (bouton relâché à l'allumage)

  dxl.begin(57600);
  dxl.setPortProtocolVersion(2.0);
  verifierMoteurs();
  rapportMoteurs("demarrage");
  effacerErreurs();

  dxl.torqueOff(ID_1);
  dxl.torqueOff(ID_2);
  dxl.torqueOff(ID_STYLO);
  dxl.setOperatingMode(ID_1, OP_EXTENDED_POSITION);   
  dxl.setOperatingMode(ID_2, OP_EXTENDED_POSITION);
  dxl.setOperatingMode(ID_STYLO, OP_CURRENT_BASED_POSITION);
  dxl.setGoalPosition(ID_STYLO, dxl.getPresentPosition(ID_STYLO));
  dxl.setGoalPosition(ID_1, dxl.getPresentPosition(ID_1));   // pas de saut à l'activation du couple
  dxl.setGoalPosition(ID_2, dxl.getPresentPosition(ID_2));
  dxl.torqueOn(ID_1);
  dxl.torqueOn(ID_2);
  dxl.torqueOn(ID_STYLO);

  referenceStylo();

  while (!lirePosition(ID_1, pos0_1)) delay(10);   // l'origine ne doit pas venir d'une lecture ratée
  while (!lirePosition(ID_2, pos0_2)) delay(10);
  derniere_pos1 = pos0_1;
  derniere_pos2 = pos0_2;
  SERIAL_RLE_OUT.print("# bouton broche ");
  SERIAL_RLE_OUT.print(PIN_BOUTON);
  SERIAL_RLE_OUT.print(" repos=");
  SERIAL_RLE_OUT.println(bouton_repos);
  SERIAL_RLE_OUT.print("# appui stylo maintien=");
  SERIAL_RLE_OUT.print(courantAppui);
  SERIAL_RLE_OUT.print(" mA depart=");
  SERIAL_RLE_OUT.print(courantDescente);
  SERIAL_RLE_OUT.print(" mA approche=");
  SERIAL_RLE_OUT.print(courantApproche);
  SERIAL_RLE_OUT.println(" mA");
  SERIAL_RLE_OUT.print("# pret stylo=");
  SERIAL_RLE_OUT.println(dxl.getPresentPosition(ID_STYLO));
  tone(ID_TONE, 440, 100);
}

void loop() {
  // Demande de la Pi (« !REGLAGE ») ; tout autre reste sur Serial2 est une réponse tardive, ignorée
  if (SERIAL_RLE_OUT.available()) {
    if (SERIAL_RLE_OUT.peek() == '!') demandePi();
    else SERIAL_RLE_OUT.read();
  }
  // Image (ou commande de test) envoyée par le jury sur Serial1
  if (SERIAL_RLE_IN.available() > 0) {
    tone(ID_TONE, 220, 50);
    echangerDonnees();      // Transfère le RLE sur Serial2 et récupère les coordonnées
    executer(true);         // dessin au bouton
  }
}
