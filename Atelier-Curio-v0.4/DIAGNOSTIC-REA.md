# Curio 2 — diagnostic d'interopérabilité, 26 décembre 2026

## Observations vérifiées
- Silhouette Studio 5.0.574.1, analyse locale de sa copie extraite, sans exécuter ni installer le logiciel.
- REA 7.2.0 fonctionne en CLI/MCP avec Node.js 22.23.4 isolé, Ghidra 12.2, Java Temurin 25.0.5.1. Aucune modification du binaire ni des configurations de Codex/AGY.
- BluetoothIO.dll : empreinte SHA256 e77433d6630e206a1b4ac4061e225d75bb305be92680848fda78cdf4d806901b. Fonctions décompilées via REA : 0x180007150 connexion (AF_BTH=32, SOCK_STREAM=1, BTHPROTO_RFCOMM=3, GUID 00000003-0000-1000-8000-00805f9b34fb d'après les octets observés ; ne pas le confondre avec l'UUID de service SPP (00001101) et vérifier le comportement avant réutilisation), 0x180007620 réception (select avec timeval 0 s, 100 microsecondes ; recv reçoit jusqu'à 136 octets ; erreur ou fin de flux déclenche une fermeture), 0x180003bb0 envoi (uniquement si état connecté, contenu fourni par l'appelant, événements de succès/erreur). Le délai select n'est PAS la cadence d'un heartbeat.
- La machine reste détectée dans Windows. COM6 s'ouvre, mais une unique demande de firmware FG (ETX) n'a retourné aucun octet en 2 s. Aucune commande moteur envoyée, port fermé.
- Le code Atelier v0.2 accepte une réponse de position de trois entiers comme mesure courante, mais il n'associe pas de timestamp de dernière réponse au statut de connexion. G/GIN renvoie des coordonnées de repère logique et un état de plume, pas une preuve d'origine mécanique. Les valeurs 163… ne sont pas interprétables sans une réponse fraîche et une mesure physique.

## Décisions pour le pilote
- Favoriser le RFCOMM natif et la file de commandes unique ; conserver COM6 comme compatibilité, pas comme preuve de connexion.
- Ne pas considérer le heartbeat comme prouvé. Ne pas envoyer de commandes inconnues ou rejouer une commande moteur après un timeout. Employer uniquement une requête d'identité/état déjà documentée comme sonde applicative de présence, à une cadence raisonnable, si nécessaire.
- Horodater chaque réponse complète, distinguer connecté / identifié / état frais / état inconnu, invalidation immédiate de la position lors d'une réponse absente ; bloquer les mouvements tant que le repère n'est pas confirmé.
- Les mesures physiques et les changements du pilote restent séparés de l'analyse binaire; éviter une deuxième session concurrente.


## Resultat experimental confirme
- Socket natif configure avec le GUID 00000003-0000-1000-8000-00805f9b34fb et BT_PORT_ANY (0xffffffff), a la difference du premier essai v0.3 (UUID SPP et port 0). Reponse authentique : CURIO 2 V1.12, 47 ms apres connexion.
- Transport integre dans la copie v0.4 : connexion 4687 ms, puis sept paires etat/position reussies (47 a 109 ms), dont une apres 10 s inactives. Etat 0, coordonnees logiques brutes constantes (162,332,10), aucune commande de mouvement.
- Ceci ne prouve ni absence ni necessite d'un heartbeat proprietaire ; le sondage d'etat documente est une surveillance applicative. L'origine physique reste a verifier ; aucun recalibrage automatique. Les tests moteurs restent soumis a la verification d'origine existante.
- Copie v0.4 separee : huit tests automatises reussis, lancement GUI teste, invalidation de la liaison et de la position lors d'un timeout ou d'une reponse inattendue, pas de reemission automatique, sondage toutes les 5 s hors moteur. Original intact.
