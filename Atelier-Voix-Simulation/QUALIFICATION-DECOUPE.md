# Qualification AutoBlade — non disponible en physique

Le témoin préparé (15 × 15 mm, une passe, profondeur saisie 2, force/vitesse saisies 1 par défaut dans le carnet) est exclusivement géométrique. X/Y sont en millimètres depuis le coin haut-gauche du papier, distinct de l'origine machine. À chaque essai, contrôler une zone vierge; 45/15 est une proposition, pas une mesure. Aucune valeur de pénétration n'est prédite. Aucune commande USB de coupe n'est implémentée.

## Sources
- Manuel constructeur en français : https://www.silhcdn.com/m/d/user-guides/curio-2-fr.pdf — p. 14 et 56 détection de hauteur, p. 41–44 pose/origine et précautions, p. 49 découpe d'essai.
- Guide AutoBlade : https://silhouetteamerica.freshdesk.com/support/solutions/articles/35000206377 et réglage : https://silhouetteamerica.freshdesk.com/support/solutions/articles/35000206373-blade-not-adjusting.
- Archive atelier 29/12/2026, Essais-materiaux et carnet : parcours envoyé, incision non traversante constatée au cran déclaré 2; deuxième passage décalé de 2 mm. Cran 3 non validé. Acquittements ne prouvent pas la coupe, le décalage n'a pas de cause vérifiée.

## Pré-requis pour une future qualification physique (non acquis)
1. Identifier précisément l'outil et le support; aucune interprétation de l'ID brut seul ou valeur Z comme mesure d'épaisseur. Pour la protection, ne pas superposer tapis et feuille de protection.
2. Vérifier origine physique, stabilité, zone vierge, hauteur, dégagement. Recueillir l'accord opérateur frais pour un protocole qualifié; un code d'aperçu ne vaut jamais autorisation USB.
3. Valider séparément, hors machine, le contrat d'un éventuel pilote: plan scellé borné, refus des entrées arbitraires, exclusivité USB existante, double accord local, arrêt opérateur, sortie sur erreur/timeout sans replay, abandon de tout plan après modification de montage.
4. Avant déploiement, vérifier les primitives AutoBlade avec documentation/logiciel constructeur et résultats encadrés par un opérateur; aucune réutilisation de scripts anciens pour contourner les protections.
5. Pour chaque future tentative distinguer commande demandée, envoyée, acquittée, position rapportée et résultat physique déclaré; aucune coupe 'réussie' sans vérification de l'opérateur (recto/verso), aucune reprise automatique.

## API actuelle
preparer_temoin_decoupe -> plan géométrique et code d'aperçu, confirmer_apercu_decoupe -> confirmation d'aperçu uniquement, dans la même session, code unique (60 secondes). annuler/controle invalident le code. Atelier Web : Réglages, témoin de découpe. Aucun accès machine.

## Maquette d'exécution (aucune liaison)
Après confirmation de l'aperçu, le nouveau code_maquette (60 secondes, usage unique) permet simuler_execution_temoin_decoupe avec les six hypothèses explicitement renseignées: operateur_present, outil_verrouille, support_immobile, hauteur_verifiee, origine_verifiee, zone_libre. Réglages > Témoin > Confirmer cet aperçu > Simuler les étapes. Aucun de ces accords ne constitue un accord local de mouvement réel. Chaque ordre, acquittement et position est synthétique dans un seul modèle, jamais de télémétrie USB. Les échecs de lecture, écart, signal périmé, arrêt et erreur d'arrêt sont testables hors ligne; au moindre incident, origine indéterminée, plan consommé, pas de repli ni de reprise automatique. Le journal simulation-temoin.jsonl est distinct des preuves physiques.
## Critères d'acceptation d'un adaptateur physique futur
- Connexion exclusive au matériel identifié, processus propriétaire et témoin d'état indépendant; aucun accès parallèle depuis Go, Studio ou Atelier.
- Correspondance identifiée par constructeur/essai encadré entre profil AutoBlade, profondeur manuelle/automatique, force et vitesse. Ne pas déduire la profondeur d'un code Z ou d'un acquittement.
- Preuve horodatée d'origine levée, statut prêt, translation entre origine papier et machine; lecture fraîche et comparaison dans les marges; validation métrologique rapportée de plusieurs passages sur zones vierges avant toute répétition au même endroit.
- Confirmation locale à deux étapes (trajet relevé puis opération), avec plan scellé borné à un seul carré et une seule passe; tout changement invalide la demande. Résultat des témoins, recto et verso observés après arrêt.
- Qualification distincte de l'arrêt matériel et logiciel, avec confirmation explicite de la limite de sécurité selon les interfaces constructeur; aucune commande automatique de retour si position inattendue. Perte de communication = statut indéterminé, jamais réussite.
- Tests avec maquette puis qualification encadrée de chaque primitive dans un protocole séparé, jamais utilisation de scripts historiques ni substitution de maquette à preuve matérielle.