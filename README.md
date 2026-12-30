# Atelier Curio 2 • Repères du 30 décembre 2026

Ouvrir Atelier Curio 2 sur le Bureau. Atelier-Web/server.cjs ouvre une fenêtre Edge locale avec Node.js 22 et les modules natifs. Le harnais réutilise le pilote Python et les confirmations locales. Outils avancés ouvre l’ancienne interface 0.12. Le dossier historique de l’interface reste nommé Atelier-Curio-v0.9.

- Atelier-Voix-Simulation héberge le serveur MCP 0.6.0, les tests de régression et le carnet partagé. Lire SKILL-DOT.md avant intervention.
- Distillation-Dot traite les retours. Les dossiers tarot et photo-relay restent à leur emplacement.
- Conserver les journaux *-progression.json et les témoins stop-*.flag à la racine. Le compteur, les protections et l’historique en dépendent.
- Archives/2026-12-29/inventaire.csv répertorie les fichiers déplacés par nom, catégorie, taille et empreinte SHA-256. Pour restaurer un élément, vérifier son empreinte et le recopier depuis sa catégorie vers la racine uniquement si le nom y est libre. Les anciens scripts peuvent piloter la machine et ne doivent pas être rejoués.
- Les chemins des anciens projets et outils de diagnostic installés sont conservés. Les rapports historiques peuvent citer les noms avant archivage.

## Données et maintenance

Agenda et essais partagés dans Atelier-Voix-Simulation/agenda.sqlite et essais.sqlite. Conserver les deux bases. Le suivi en direct lit progression-dot.json et parcours-dot.json. Les instantanés ne valent pas autorisation. Ne jamais rejouer un ancien travail.
Vérifications hors matériel avec Node.js 22, node Atelier-Web/test-server.cjs et node Atelier-Web/test-singleton.cjs. Le mode --no-open désactive l’USB. La fenêtre normale utilise les options du serveur MCP et un port local dynamique. Un seul lanceur sur le Bureau, sauvegardé avant migration dans sauvegarde-avant-0.5.0.
Interface fondée sur les guides CSS Layout et Responsive Tables de https://github.com/googlechrome/modern-web-guidance.
## Commandes de Dot

| Fonction | Usage |
|---|---|
| `agenda` | Historique de l’Atelier par jour local AAAA-MM-JJ, recherche ou suites ouvertes. Aucun mouvement. |
| `agenda_noter` | Ajouter une note et la prochaine étape dictées par l’opérateur. |
| `agenda_terminer` | Clore une suite explicitement terminée par l’opérateur, sans lancer de travail. |
| `analyser_image` | Analyse automatique existante, recommandations et métriques, aucun ordre. |
| `annuler` | Annule les confirmations locales, ne remplace jamais l'arrêt physique. |
| `apercu` | Aperçu de placement: bornes du plan Atelier, non mouvement; mêmes paramètres que plan_atelier. |
| `bilan_reglages` | Compare uniquement les essais du même profil. Préciser épaisseur dans matière. |
| `calibrer_hauteur` | Précontrôle de hauteur. Lecture USB facultative, sans mouvement. Jamais de mesure déduite de Z. |
| `catalogue` | Recherche lecture seule dans le véritable catalogue Atelier. |
| `catalogue_agent` | Recherche la copie agent qui contient les imports et favoris locaux. |
| `catalogue_annoter` | Modifie notes et tags uniquement dans la copie agent. |
| `catalogue_favori` | Bascule favori uniquement dans la copie agent. |
| `catalogue_importer` | Importe une référence dans la copie agent, jamais dans l'Atelier actif. Source inchangée. |
| `connaissance` | Restitue les observations distillées locales avec leur provenance, jamais une autorisation. |
| `controle` | Enregistre une observation opérateur, jamais télémétrie. |
| `diagnostic_machine` | Présence Windows uniquement. Pour lecture réelle utiliser identifier_outils. |
| `enregistrer_hauteur` | Consigne deux lectures et la vérification manuelle déclarée. Aucune commande. |
| `essai_releve` | Essai 5 mm puis retour. Accord local obligatoire, logements vides et origine relevée. |
| `etat` | Etat et presence Windows en un appel. Bluetooth reference ne prouve pas une connexion. |
| `etat_atelier` | Versions installées et disponibilité du tableau de bord et du carnet, sans connexion machine. |
| `executer_essai` | Carré témoin centré de 3 mm à dessiner sur une chute du même format. Deux confirmations. Après valider_travail, accord local obligatoire. Profil papier_feutre 1/1/1. |
| `executer_perimetre` | Contour rectangulaire du dessin, feutre relevé puis retour à zéro. Aucun tracé. Après valider_travail, accord local obligatoire. Profil papier_feutre 1/1/1. |
| `executer_travail` | Dessin complet au feutre sur papier après contour et double confirmation. Après valider_travail, accord local obligatoire. Profil papier_feutre 1/1/1. |
| `feedback_atelier` | Enregistre un problème observé et proposition sourcée; aucun déploiement automatique. |
| `feedback_liste` | Liste les propositions non automatiquement appliquées. |
| `identifier_outils` | Lecture USB directe sans mouvement ni code. |
| `image_apercu` | Aperçu bitmap local de la source catalogue. |
| `ingerer_observation` | Ingestion locale dédupliquée. Entrée = fait distillé et source; ne transforme pas en ordre. |
| `journal` | Retourne les derniers événements locaux, jamais les résultats physiques. |
| `lancer_simulation` | Validation exacte par opérateur; calcule localement le trajet. Aucun envoi physique. |
| `lettrage` | Convertit texte en contours fermés SVG par Atelier; PNG aperçu. |
| `noter_essai` | Enregistre un retour opérateur explicite, note 1 à 5, profondeur en crans seulement pour découpe. Aucun envoi. |
| `observations_hauteur` | Dernières observations manuelles du tableau, jamais des autorisations ni des mesures numériques. |
| `ouvrir_panneau_feutre` | Ouvre le dernier plan validé. Deux confirmations locales avant contour et tracé. |
| `perimetre_gravure` | Aperçu XY en mm, objets identiques non tournés. Dessin feutre, gravure plexi scotché ou découpe. Aucun mouvement. |
| `plan_atelier` | Calcule le plan existant de l'Atelier et valide les marges, hors ligne; aucune exécution. |
| `preparer` | Prépare seulement le carré témoin fixe. Ne déplace pas la machine. |
| `preparer_export` | Préparation existante avec axe/contour, rotation, miroir, ajustement et export SVG/JSON. Pas de machine. |
| `rapport_execution` | Journaux historiques et dernier panneau Dot. Une progression ne prouve pas le résultat physique. |
| `reprendre_travail` | Diagnostic de reprise uniquement, identifiant exact de rapport_execution. |
| `surveiller_travail` | Dernier panneau Dot : progression, incident et temps restant estimé. Aucune reprise automatique. |
| `valider_travail` | Centre un dessin catalogue dans la zone utile. Papier seulement pour le panneau USB. Ne déplace rien. |
| `zone_utilisable` | Rectangle XY en mm. Origine support ox,oy. Marge 10 minimum, plexi +20 en haut. |
