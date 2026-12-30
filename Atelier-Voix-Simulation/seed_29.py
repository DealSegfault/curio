import mcp_curio as m
src="Appel vocal Curio du 29 décembre, live_u161_F0PH7p3oMWzfD0Va9kPmZkZtkTCjQgXd (transcription disponible dans contexte)"
for cat,obs in [
("incident","Deux carrés décalés latéralement de 2 mm après retrait et remise de la lame; causalité non démontrée."),
("observation","Profondeur 2 et force annoncée 1: trait observé, ne traverse pas le papier Clairefontaine; le test à 3 reste non validé."),
("incident","Contradictions vocales sur la disponibilité USB et le départ réel; aucune confirmation machine ne doit être inventée."),
("procedure","Repérage à vide et découpe réelle sont deux essais distincts; confirmation fraîche propre à chaque opération."),
("observation","Le capteur du porte-outil 2 descendait près du bord; repositionnement au-dessus de la feuille a permis le retour au point initial selon opérateur."),
("limite","Origine machine et origine papier distinctes. Ne jamais ajuster la plaque en débordement pour compenser une origine non validée."),
("limite","La valeur numérique de mesure d'épaisseur ne peut pas être récupérée par interface connue; déclarations de l'opérateur seulement.")]:
 print(m.ingerer_observation(src,obs,cat))
