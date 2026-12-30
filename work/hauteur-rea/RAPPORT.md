# Curio 2 — Détection physique de hauteur

Analyse locale en lecture seule de Silhouette Studio 5.0.574.1, empreinte SHA-256 e2fe25b7f872f8cc9ceda60da1ce77762d73423aacf25238c354dc15e2b900e1. Les nombres hexadécimaux ci-dessous désignent des positions dans le fichier, pas des commandes. Les extractions REA 7.2.0 sont dans ce dossier. Le rapprochement avec les références natives utilise les symboles COFF et la lecture statique x64 avec pefile et Capstone.

## Résultats

- La préférence auto_media_thickness est consultée dans CutJob.action_supports_TP (référence à 0xda9799). Sa présence ne prouve pas une activation matérielle.
- Le parcours guidé slideshow_logic_send.detect_thickness utilise media_thickness à 0xa9d78a9. La lecture d’un résultat et le lancement du capteur sont deux opérations à distinguer.
- CutJob.command_TP (0xdac470) renvoie au constructeur PCode_command.TP (0x25562a0). Il compose un texte interne avec deux composantes numériques extraites d’un Vec2 et séparées par une virgule. Un point de mesure est une hypothèse. Unités, ordre des axes, origine et fonction physique restent à confirmer.
- Le calcul du travail utilise également une mise à jour de tool_height à partir de media_thickness (0xdbe90f). Elle ne donne pas une mesure en millimètres au harnais.
- Le pilote GPGL sélectionne les commandes selon la classe de machine et l’identifiant. CutterCommandSet charge sa table via CutterConfig.CSV. Le type déclaré de cette ressource est EncryptedStringArchive. La table n’a pas été déchiffrée.

## Limite et validation à obtenir

Aucune trame de déclenchement ni réponse capteur n’est établie. Ne pas envoyer les noms internes. La prochaine preuve utile est une comparaison de journaux constructeur ou de relevés USB autorisés, limités à la Curio, sur un même montage et la même version de firmware, avec mesure puis sans mesure automatique. Séparer lecture de statut, déclenchement, résultat et réglage de l’outil. Ne pas rejouer le travail. Ne pas déduire une hauteur du Z ou d’un simple retour au repos.

## Complément — firmware mécanique V1.16

La recherche directe dans le micrologiciel a permis de dépasser la limite de l’analyse de Studio. Copie locale curio2-v116-mechanics-readonly.bin, SHA-256 927B0759CA4762F936F4D995F21BCC64EBBA7FA61AC6F70927E510383B10F07D. Adresses du contrôleur Thumb, base 0x1a008000. Reproduction hors ligne depuis la racine avec python work/fw_dispatch.py et Capstone.

Le répartiteur à 0x1a01846e traite les deux caractères, le premier dans l’octet de poids fort. Le cas TP à 0x1a01860a aboutit à 0x1a01b3ac. Le cas TR à 0x1a018616 aboutit à 0x1a01b582.

- TP, sélecteur 1, branche 0x1a01b45c. Lit une valeur signée déjà stockée via 0x1a01f4da puis la divise par 20. Ne constitue pas un lancement du capteur.
- TP, sélecteur 0, branche 0x1a01b3e4. Lecture de deux paramètres, transformation et mouvement, appel capteur à 0x1a01f486, mémorisation puis retour. La branche d’échec stocke 4000, ce qui peut ensuite donner 200. Le sélecteur 9 déclenche également une trajectoire et un appel au capteur, avec un format de réponse distinct. Aucun des deux n’a été testé physiquement. Ne pas déduire les coordonnées physiques directement de la paire avant qualification de la transformation et du décalage capteur.
- TR, sélecteur 1, branche 0x1a01b5e2. Lecture d’un indicateur binaire. Le sélecteur 0 possède une voie séparée qui modifie l’état. Le bit lu ne prouve pas l’adhérence du papier ni la présence du plateau.

Essai USB réel en lecture seule sur CURIO 2 V1.16 avec verrou exclusif. TP1 a répondu 200, TR1 a répondu 0. État de repos et position brute (0,0,10) avant et après. Le harnais expose lire_media_v116 en lecture seule, sans conversion en millimètres ni validation automatique. Aucun ordre de mise en mouvement ni d’activation envoyé.

## Premier cycle physique V1.16 sur A4
Plateau actif TR1=1, maintien confirmé par opérateur, logements vides, repos à (0,0,10), TP1=200. Un seul TP0,3000,3000 avec ETX sous verrou USB. Réponse 8 après 7,3 s. Repos 0, position (3000,3000,10), TP1=8, TR1=1. Pas de retour origine commandé. Concordance au point nominal (150,150) uniquement. Décalage optique non vérifié visuellement, unité physique non étalonnée. Ne pas utiliser 8 comme profondeur d’outil.

## Relevage du logement 1 sans translation, V1.16

REA 7.2.0, Studio local, sortie texte dans work/hauteur-rea/levage.json. Vérification statique par python work/rea_levage.py depuis la racine.
TQ, pen_up_height, règle une consigne (0x1a013f1a) puis peut appeler 0x1a0137b6 si le logement 1 est sélectionné. Ne garantit pas un dégagement complet.
La routine distincte 0x1a013d9a demande une cible zéro à 0x1a01396c sauf si son état vaut déjà 1. Appel isolé repéré dans une branche conditionnelle de maintenance. Aucune validation en mode USB normal. TF agit aussi sur le 2 et peut régler la lame. TP engage les axes. Aucun de ces chemins ne doit remplacer le bouton de désarmement.
La position logique (0,0,10) a déjà été observée avec le logement signalé bas. Une preuve physique du relevage et de l’absence de mouvement XY reste nécessaire. Aucune commande envoyée.
