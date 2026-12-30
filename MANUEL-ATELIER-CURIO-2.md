# Manuel utilisateur — Atelier Curio 2

## Présentation

Atelier Curio 2 est le tableau de bord local de préparation et de suivi pour Silhouette Curio 2. Il réunit un carnet d’atelier, une bibliothèque de motifs, des outils de placement et de validation, ainsi que des fonctions de suivi.

L’aperçu à l’écran sert à préparer un travail. Il ne prouve pas qu’un outil a bougé ni qu’un dessin, une gravure ou une découpe a été réalisé. Les fonctions de dessin physique sont limitées au profil feutre sur papier et demandent des confirmations locales distinctes.

## Démarrer et naviguer

Ouvre le raccourci **Atelier Curio 2** sur le Bureau. Une fenêtre locale s’ouvre dans Edge. L’atelier affiche quatre sections dans la barre latérale.

- **Agenda** conserve les notes, les étapes à reprendre et l’historique.
- **Création** sert à choisir un motif, le placer et vérifier ou exporter un plan.
- **Réglages** rassemble les observations de hauteur et le carnet d’essais.
- **Suivi en direct** présente l’état du dernier panneau de travail et les parcours enregistrés.

Le bouton **Outils avancés** ouvre l’ancienne interface dans une autre fenêtre. Évite d’utiliser simultanément deux interfaces susceptibles de piloter la machine.

## Agenda

Le calendrier indique les jours ayant des entrées. Utilise les flèches pour changer de mois, **Aujourd’hui** pour revenir à la date courante et **Dernier jour d’activité** pour retrouver la dernière activité enregistrée. **Toutes les dates** et le champ de recherche permettent de parcourir l’historique. La case **Imports inclus** ajoute les entrées importées à la liste.

Pour consigner une observation, choisis **Ajouter une note**, indique un projet, un résultat ou une observation, puis éventuellement la prochaine étape. Les champs Projet et Résultat ou observation ne remplacent pas un rapport d’exécution.

Une étape non terminée apparaît dans **À reprendre**. Le bouton **Étape terminée** clôt cette étape dans le carnet après confirmation. Il ne lance aucune action sur la machine.

**Rouvrir le dessin** renvoie le fichier vers Création pour préparer un nouveau plan. Cela ne reprend pas un travail physique.

## Création et placement

### Choisir un motif

Dans la bibliothèque, cherche un nom ou parcours les pages. Clique sur une vignette pour remplacer le motif actif. Utilise son bouton **+** pour ajouter ce motif à la planche sans remplacer les autres. L’étoile filtre les favoris. Le bouton d’étoile près du titre ajoute ou retire le motif actif des favoris de la bibliothèque Dot.

Le bouton **Importer des fichiers** ouvre le sélecteur de fichiers de l’Atelier. Les éléments importés sont ajoutés à la bibliothèque de travail de Dot. **Créer un lettrage** produit un SVG à partir du texte, de la police, de la hauteur et de l’angle indiqués. L’option Pochoir utilise des majuscules de type Stencil. Vérifie les ponts d’un pochoir avant toute découpe.

### Placer et organiser les motifs

La feuille centrale montre le support, la zone utile et les motifs. Les coordonnées X et Y sont en millimètres depuis le coin supérieur gauche du support. Sélectionne un motif dans le menu **Motif actif**, ou clique sur son contour dans la feuille. Glisse le motif pour le déplacer. Tire un des quatre coins verts pour agrandir ou réduire le motif sans le déformer. Les dimensions affichées sont en millimètres. Si le contour devient rouge, vérifie l’écart entre les motifs et les marges. Valide de nouveau le plan après modification.

- **Dupliquer** ajoute une copie du motif actif.
- **Retirer** supprime le motif actif de la composition.
- **X** et **Y** règlent sa position.
- **Écart** indique la séparation minimale entre motifs.
- **Centrer** centre le motif actif dans la zone utile.
- **Ranger** cherche une disposition compacte pour les motifs présents.

Les champs **Largeur**, **Hauteur** et **Marge** règlent le support. Les boutons **A4** et **305 × 305** appliquent les formats correspondants. **Largeur du motif**, **Rotation** et **Miroir** modifient le motif actif.

En mode **Planche libre**, les motifs se placent individuellement. En mode **Multi-cartes**, l’Atelier prépare des emplacements rectangulaires avec une quantité, une largeur, une hauteur et un écart. Cet aperçu ne contient pas les formes des motifs et ne constitue pas un tracé.

### Profils et marges

Le profil **Dessin · feutre** applique les limites de placement prévues pour le feutre, notamment X de 20 à 210 mm et Y de 20 à 285 mm. Le profil **Gravure · plexiglas** ajoute une marge de 20 mm en haut pour le ruban. Le profil **Découpe · aperçu** sert à vérifier une géométrie. La découpe physique n’est pas disponible dans cette interface.

Le bouton **Vérifier le plan** calcule les limites et vérifie la géométrie, les marges et l’écart. Corrige les motifs signalés hors zone avant de continuer. Toute modification du support, des motifs ou de leurs positions invalide la validation précédente. Recommence la vérification après modification.

### Choisir le tracé et optimiser

Dès que tu sélectionnes un motif, la rubrique **Tracé** affiche les variantes disponibles avec leur nombre de traits avant arrondi. Clique sur une méthode pour voir son rendu sur la feuille. La recommandation dépend de l’image, de sa largeur et de la pointe de référence. Les méthodes allégées peuvent omettre des détails. Les fichiers vectoriels gardent leur tracé d’origine. La rotation et le miroir s’appliquent au motif actif.

Pour un dessin au feutre, la validation du plan lance le guide de montage. Sur A4 avec la Curio 2 V1.16, active le plateau sur la machine. L’Atelier vérifie son état jusqu’à huit minutes et passe à la hauteur dès que le plateau est signalé actif. Si une mesure du montage est retrouvée, vérifie que la feuille est restée en place. Sinon, confirme les conditions affichées avant de lancer la mesure A4 ou utilise le guide manuel. Pour les autres formats, suis les étapes manuelles de fixation et de mesure. Choisis **Nouveau montage** si la feuille ou son support a changé.

Le menu **Analyser ou exporter** est masqué pour une photo en mode dessin. Lorsqu’il est disponible, l’export reprend la méthode de chaque motif aux positions de la planche libre.

Lors de la vérification du dessin au feutre, les traits réduits à un point au pas de 0,05 mm sont écartés. Leur nombre apparaît avec les traits conservés. Le fichier source reste intact. Si aucun trait ne subsiste, le tracé est refusé.

## Réglages et essais

Choisis le mode **Dessin**, **Gravure** ou **Découpe**, puis renseigne le matériau et son épaisseur, l’outil et la fixation. Ces informations identifient le profil auquel se rapportent les observations et les essais.

### Observer la hauteur

Fixe le support à plat. Vérifie que le capteur du porte-outil 2 se trouve au-dessus du matériau, à distance du bord. Pour une surface réfléchissante, place une zone de ruban mat hors du motif.

1. Choisis **Lire avant** pour enregistrer une lecture USB.
2. Appuie sur le bouton de détection de la Curio et attends l’arrêt complet.
3. Choisis **Lire après arrêt** pour enregistrer la seconde lecture.
4. Coche la vérification manuelle si tu as contrôlé la mesure sur la machine.
5. Utilise **Consigner ma vérification** pour ajouter l’observation au carnet.

La lecture USB consigne des valeurs d’état et de position. Elle ne calcule pas l’épaisseur du matériau. Le logiciel ne détecte pas automatiquement l’appui sur le bouton de la machine. Choisis **Nouveau montage** après un changement d’outil, de lame, de feuille, de support, d’origine ou de profondeur.

### Consigner un essai

Les curseurs Force, Vitesse et Passes, ainsi que le cran AutoBlade en mode Découpe, servent à décrire un essai. Renseigne le résultat, la note sur 5 et la conformité, puis choisis **Enregistrer l’essai**. **Comparer ce profil** compare les résultats enregistrés pour la même matière, le même outil et la même fixation.

Ces curseurs sont des valeurs de carnet. Ils n’envoient aucun réglage au pilote. Pour le dessin sur papier, choisis **Vitesse du feutre** dans Création avant de vérifier le plan. La vitesse 1 est sélectionnée par défaut. La vitesse 2 permet un tracé plus rapide. La force reste à 1 avec une seule passe. Vérifie le résultat sur une chute.

### Témoin de découpe

Le témoin de 15 mm prépare un aperçu et peut simuler des étapes à partir d’hypothèses cochées. Cette fonction est virtuelle. Elle ne commande pas l’AutoBlade, ne lit pas la machine et ne réalise aucune découpe réelle.

## Suivi en direct

Le suivi présente l’étape, le pourcentage, le nombre de traits ou d’étapes confirmés, le temps écoulé et une estimation du temps restant. Le schéma du parcours représente le plan et les éléments confirmés. Il ne constitue pas une télémétrie continue de la pointe.

Pour un travail au feutre, valide d’abord un plan dans Création avec la Curio connectée en USB. Le panneau **Temps estimé du dessin** indique la durée théorique selon le parcours et la vitesse choisie. Cette estimation couvre le dessin et exclut le montage, le contour de contrôle et les confirmations. Les actions deviennent disponibles après vérification du montage. Chaque action ouvre un panneau local distinct.

- **Périmètre relevé** prépare le contour à blanc sans tracer le dessin.
- **Carré témoin de 3 mm** prépare un essai sur une chute du même format.
- **Dessin complet** prépare le tracé du plan validé.

Suis les confirmations affichées localement sur le PC. Vérifie le montage, la fixation, l’origine, la zone libre et l’outil avant de confirmer. Après tout changement, retourne dans Création et valide à nouveau le plan. Les contrôles et les confirmations ne remplacent pas la surveillance physique de la machine.

**Demander l’arrêt logiciel** envoie une demande d’arrêt au panneau. En cas de danger, utilise l’arrêt physique de la machine. Un ordre déjà transmis peut ne pas être annulé par le logiciel.

Si le signal du panneau s’interrompt, vérifie sur la Curio que le chariot est immobile, à l’origine et relevé. **Vérifier après l’interruption** confirme le repos à l’origine par une lecture USB et clôt le suivi. Vérifie ensuite le plan et le montage avant un nouveau départ. **Vérifier la reprise** affiche un diagnostic à partir d’un rapport antérieur.

## Comprendre l’état USB

La mention **USB détecté** signifie que Windows voit un périphérique USB correspondant. Elle ne confirme pas à elle seule une communication opérationnelle, la bonne position, l’outil monté ou un résultat physique. Les lectures et résultats doivent être interprétés selon l’écran et l’action qui les a produits.

## En cas de problème

- Si la bibliothèque ne s’affiche pas, vérifie que l’Atelier local est ouvert, puis recharge sa fenêtre.
- Si un motif ne se place pas, réduis sa taille, vérifie la marge et l’écart, puis relance **Vérifier le plan**.
- Si un signal de suivi est interrompu ou périmé, ne relance pas l’action. Contrôle la machine et l’origine avant toute nouvelle préparation.
- Si l’Atelier ne répond plus, ferme sa fenêtre puis relance le raccourci du Bureau. Ne démarre pas en parallèle les anciens outils et le nouvel Atelier.
- Pour un incident en cours, utilise l’arrêt physique si la situation l’exige, puis vérifie la machine avant toute autre action.

## Repères essentiels

- Une validation ou un export décrit un plan. Cela ne certifie pas une exécution physique.
- Les notes, observations, analyses et simulations ne sont pas des autorisations de mouvement.
- Le dessin complet par le panneau est prévu pour le feutre sur papier selon le profil fixe de l’Atelier.
- La gravure physique et la découpe physique ne sont pas exécutées par la vue Création.
- Après une modification du plan ou un incident, valide et vérifie à nouveau avant de préparer une action.
