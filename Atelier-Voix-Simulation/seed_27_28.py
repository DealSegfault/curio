import mcp_curio as m
rows=[
("01a2b877-8bdd-73bb-b610-7c9a34d2773f","incident","27 décembre : interruption attribuée à un plateau glissé ; vérifier fixation et clips."),
("01a2b822-06bf-707d-8fb5-4f5ae258d93d","observation","27 décembre : plexiglas déclaré 1,2 mm, scotch opaque à la mesure hors dessin."),
("01a2b821-0b16-76df-981b-f9f164da2506","procedure","27 décembre : mesure de hauteur côté porte-outil 2 distinct de l'outil utilisé."),
("01a2b906-c10b-77c4-9266-a22dcbe3fc47","procedure","27 décembre : re-détection de hauteur après changement ; attendre arrêt complet."),
("01a2b8ef-1328-7623-9586-081ccb38b031","procedure","27 décembre : origine X/Y plaque, marge générale 10 mm et marge haute supplémentaire 20 mm distincte pour zone de scotch."),
("Sentinel_be31d1dae54481918e90502fea46fe7f","incident","28 décembre : opérateur a arrêté la machine après dépassement d'un centimètre de la limite droite."),
("Sentinel_ab1260655ae48191887d2a76fb3396eb","incident","28 décembre : arrêt après dix traits, erreur USB, retour zéro non confirmé."),
("01a2bcf4-b906-7591-ae5d-584d0440c000","observation","28 décembre : tour de piste après redémarrage vu par opérateur ; ne pas présumer zéro."),
("01a2bd4d-7533-751d-8d7b-8a717ea9f860","procedure","28 décembre : feu vert contour à vide B limité à ce contour, pas à la gravure."),
("01a2bd95-d7ac-75ac-ac44-be45202ba548","observation","28 décembre : test C limité à trois traits V2/P1, retour et emplacement/texture confirmés verbalement."),
("01a2bd97-0312-75c4-ab6a-190488f91637","observation","28 décembre : autorisation distincte pour poursuivre C depuis quatrième trait, sans refaire témoins."),
("01a2b928-db5d-7521-a7b2-a1e4bc1be729","procedure","27 décembre : tirage en miroir ; séparer taille, orientation et miroir."),
("01a2bd97-0312-75c4-ab6a-190488f91637","procedure","28 décembre : supervision opérateur, mains hors zone mouvement, pause en cas de souci.")]
for source,cat,fact in rows:print(m.ingerer_observation("Transcript atelier (inventaire séance), message "+source,fact,cat))
