# Diagnostic Bluetooth de la Curio 2 — 26 décembre 2026

## Analyse de Silhouette Studio 5.0.574.001

L'installateur signé a été extrait sans installation. Aucun composant propriétaire n'est inclus dans Atelier Curio. REA n'a pas pu être installé : l'accès au registre npm est refusé dans l'environnement de travail. L'analyse de repli consiste à lire les imports PE et les noms de fonctions encore visibles dans les exécutables.

Observations vérifiées :

- Studio distribue un processus auxiliaire `ss_bluetooth.exe` et un module `BluetoothIO.dll`.
- La DLL importe les API Windows `BluetoothFindFirstDevice`, `BluetoothFindNextDevice` et `BluetoothFindDeviceClose`. Les imports Winsock, initialement sous forme d'ordinaux, ont été résolus avec la table d'exports de la DLL système : `socket`, `connect`, `send`, `recv`, `select`, `shutdown` et `closesocket`, notamment.
- Les noms `BluetoothIO.Tick`, `BluetoothIO_imp.poll`, `BluetoothIO_imp.append_send_queue`, `BluetoothIO_imp.RequestConnect`, `Connection_bluetooth.poll`, `bluetooth_device_2.poll` et `bluetooth_device_2.MICROSECONDS_BETWEEN_DISCONNECT_AND_CONNECT` subsistent dans les exécutables.
- Ces noms indiquent une gestion asynchrone, une file d'envoi et une temporisation de reconnexion. Ils ne démontrent ni le contenu d'un heartbeat envoyé à la Curio, ni sa périodicité. Aucun désassemblage complet n'a été réalisé par REA.

## Diagnostic indépendant

`diagnostic_bluetooth.py` ne transmet que `FG` (identification) suivi de ETX et `ESC ENQ` (demande de statut). Il ne transmet aucune commande motrice et consigne les délais, les erreurs et les trames reçues. Il compare une connexion inactive à une connexion entretenue par des demandes de statut.

Exemple :

```powershell
& 'C:\Program Files\Inkscape\bin\python.exe' diagnostic_bluetooth.py --port COM6 --duration 35 --interval 2
```

`rfcomm.py` constitue une implémentation indépendante, expérimentale, de RFCOMM natif avec résolution SDP par le UUID standard du profil Serial Port. Elle ne modifie aucun pilote, n'envoie aucune commande par elle-même et n'est pas activée dans l'application graphique. Un test local de réception de plusieurs trames dans un tampon, de délai de lecture et de purge a réussi ; la connexion avec le matériel reste à valider.

Pour comparer les transports, utiliser l'adresse Bluetooth de sa propre machine :

```powershell
& 'C:\Program Files\Inkscape\bin\python.exe' diagnostic_bluetooth.py --rfcomm '00:00:00:00:00:00' --duration 35 --interval 2
```

Remplacer l'adresse d'exemple par celle de la Curio 2 appairée. Fermer tout autre logiciel connecté à la machine. Les essais Bluetooth ne sont pas simultanés.

## Résultats provisoires sur le PC de développement

- L'appareil CURIO 2 est reconnu par Windows, appairé et authentifié ; le pilote SPP standard (COM6) est présent. La liaison active était absente lors de la dernière énumération Windows.
- Avant fermeture des autres logiciels : accès COM6 refusé. Après fermeture : délai d'ouverture COM6 expiré (erreur Windows 121).
- Connexion directe RFCOMM : délai de 15 secondes expiré. Aucune commande protocolaire n'a alors été envoyée.
- À ce stade, aucune mesure comparant le silence et le polling n'a pu être effectuée, car la liaison n'a pas été établie.
- Les quatre tests locaux de tramage, expiration, purge et fermeture de `test_rfcomm.py` réussissent. Ce ne sont pas des tests matériels.

Prochaine étape : redémarrage électrique de la Curio, connexion unique, puis comparaison entre 35 secondes de silence et 35 secondes de polling toutes les deux secondes. On ne pourra conclure au caractère nécessaire du heartbeat qu'en observant une différence reproductible.

Documentation :
- https://learn.microsoft.com/fr-fr/windows/win32/bluetooth/bluetooth-and-connect
- https://github.com/morluto/rea
