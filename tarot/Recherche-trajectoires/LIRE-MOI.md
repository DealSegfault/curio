# Recherche de vitesse : L’Hermite sur Curio 2
**Étude hors machine, 26 décembre 2026.** Aucune commande envoyée au traceur. Aucune modification du logiciel Atelier. Même A4 et même plan de 604 polylignes.

## Résultat principal
| Variante | Longueur sur papier | Déplacements entre traits, départ/retour compris | Temps |
|---|---:|---:|---|
| Ordre initial | 8 982,14 mm | 2 631,05 mm | 44 min 13 s au feutre, vitesse 1 (journal) |
| Atelier v0.5 | 8 982,14 mm | 1 973,19 mm | 10 min 43,9 s, parcours entièrement **à vide** (journal) |
| Recherche itérée, hors machine | 8 982,14 mm | **1 895,06 mm** | Non mesuré sur machine |

Le parcours d’essai à vide inclut aussi tous les points des 8,98 mètres normalement tracés. Ce ne sont pas 10 min 44 pour seulement 1,97 m de mouvements d’approche. La vitesse moyenne sur la totalité des 10,96 m était 17,0 mm/s ; l’aller-retour isolé de 200 mm donnait 62,54 mm/s aux trois positions 1, 5 et 10 avec le feutre levé. Ce dernier essai ne mesure pas la vitesse sous encre.

La recherche supplémentaire épargne **78,12 mm**, soit **3,96 %** de déplacements entre traits mais seulement **0,71 %** du parcours physique. Aucune estimation de minutes fondée sur ce seul pourcentage ne serait fiable. À titre d’illustration uniquement : à 62,54 mm/s constants sur ces 78,12 mm, cela représenterait 1,25 s de translation ; sur les petites liaisons, les accélérations et les attentes comptent aussi.

## Algorithmes évalués

1. **Changer l’ordre et le sens des traits, sans toucher à leur forme.** La recherche conserve à la fois l’identité des 604 chemins et le multiensemble des segments non orientés, vérifié après optimisation. Elle effectue une optimisation exacte des sens pour un ordre donné (programmation dynamique à deux états), des échanges 2-opt, des déplacements de traits et de petites perturbations de groupes. La variante de recherche part du plan v0.5 ; elle ne remplace pas le fichier utilisé pour le dessin.

2. **Tester la limite du réordonnancement.** Un tour valide apparie les 1 208 bouts des chemins et deux ports au zéro. La relaxation transforme cet appariement en affectation bipartite, sans contrainte de tour unique ; réutiliser le même trait aux deux extrémités d’une liaison est interdit. La moitié du coût minimal d’affectation est une borne inférieure du vrai tour. Valeur duale vérifiée : **1 662,36 mm à vide au minimum** pour ces chemins fixes. Même le meilleur simple tri possible ne peut donc économiser plus de 311 mm comparé à v0.5, soit **2,84 % du déplacement XY total** dans cette configuration. Il ne s’agit pas d’une borne du temps.

3. **Raccorder des traits existants.** Examiner l’ensemble du graphe, pas seulement les débuts de chemins : 1 208 sommets impairs, donc au moins 604 chemins ouverts pour couvrir tous les segments sans redessiner ni ajouter un trait. Le plan atteint déjà cette borne. Même en découpant les segments passant par un sommet existant (255 incidences), les 604 chemins sont encore nécessaires. Ne pas ajouter de « petits ponts » dans les lettres ou les hachures.

4. **Simplifier sous tolérance (Douglas–Peucker).** Calcul sur les polylignes dans leurs coordonnées physiques. Réduction exacte des points colinéaires : nulle. À 0,05 mm : 10 547 points contre 10 558 ; à 0,10 mm : 9 573 (−9,3 %) ; à 0,15 mm : 5 755 (−45,5 %). Ce sont des mesures de points, pas des minutes économisées. L’écart mesuré est par rapport au tracé de départ, pas au dessin idéal. Le trait change à tolérance non nulle ; la lisibilité et la topologie du lettrage et des hachures ne sont pas garanties. Garder la version exacte, proposer un aperçu de comparaison avant toute épreuve.

5. **Profiler le temps et anticiper les ralentissements.** Le pilote de dessin attend l’état prêt et la position **2 372 fois** au cours du parcours dessiné, hors encadrement préalable, contre **881** pour le parcours à vide comparé. Les attentes ne sont pas toutes du temps perdu : la machine travaille pendant une partie de ces intervalles. Une anticipation de la vitesse selon courbure et accélération peut modéliser les petits segments ; le micrologiciel Curio décide de la vitesse effective. Ne pas confondre un simulateur TOPP-RA ou Klipper avec des réglages disponibles dans la Curio. Vérifier les points d’arrêt via journal, sans désactiver les vérifications, la limite de trame ni les arrêts.

## Prochain test recommandé, non lancé
Prendre un seul petit motif représentant la page : hachures, lettre et contour courbe. Sur papier d’essai, garder géométrie, outil, pression, taille, contrôles et lots identiques, changer **une variable à la fois**. Comparer les temps sous encre, les temps de mouvement à vide, d’attente d’état et de levée/descente, et le tirage visuel. Pour la vitesse de dessin proprement dite, comparer la même géométrie au feutre avec deux vitesses prévues par le constructeur, puis vérifier si les hachures s’empâtent ou si l’on observe un décalage. Ne pas reprendre un essai si le socle glisse ou si la feuille bouge. Cinq minutes au feutre n’est pas une prévision validée.

## Sources
- Silhouette/Graphtec Japon, fiche Curio 2, **100 mm/s maximum de coupe**, pas une moyenne pour les lettres : https://product.silhouettejapan.co.jp/cuttingmachine/curio2/
- vpype, référence du logiciel de préparation des tracés (tri des lignes, 2-opt, fusion, simplification) : https://vpype.readthedocs.io/en/stable/reference.html
- Helsgaun, recherche k-opt : https://forskning.ruc.dk/en/publications/generalk-opt-submoves-for-the-lin-kernighan-tsp-heuristic/
- NetworkX, graphes eulériens : https://networkx.org/documentation/stable/reference/algorithms/euler.html
- OR-Tools, modèle d’affectation linéaire : https://developers.google.com/optimization/assignment/linear_assignment
- Shapely, simplification Douglas–Peucker : https://shapely.readthedocs.io/en/stable/reference/shapely.simplify.html
- Klipper, planification en anticipation (comparaison seulement) : https://www.klipper3d.org/Kinematics.html#look-ahead
- Pham et Pham, paramétrage temporel de trajectoires contraintes, TOPP‑RA : https://arxiv.org/abs/1707.07239

## Fichiers voisins
`graphe_et_precision.py` : bilan des sommets et tolérances, Python standard.
`borne_trajet.py` : calcul de la borne, Python et NumPy.
`recherche_ordre.py` : recherche reproductible (187 itérations, graine fixée), Python et NumPy.
`ordre-recherche.json` : indices des chemins et sens de parcours exclusivement ; ce n’est pas un programme pour la machine.

