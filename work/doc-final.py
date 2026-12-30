from pathlib import Path
import sys
src=Path('Atelier-Voix-Simulation').resolve()
sys.path.insert(0,str(src))
import mcp_curio as m
print(m.etat_atelier())
skill=Path.home()/'.codex/skills/atelier-curio/SKILL.md'
s=(src/"SKILL-DOT.md").read_text('utf-8-sig')
a=s.index('# Atelier Curio')
b=s.index('Consulter tools/list')
s=s[:a]+'''# Atelier Curio 2 • Interface Node.js et harnais 0.6.0

Le seul raccourci « Atelier Curio 2 » ouvre le serveur local Atelier-Web/server.cjs et la fenêtre Edge de l’atelier. Agenda, Création, Réglages, Suivi en direct. Outils avancés conserve les fonctions historiques de la version Python 0.12. Ne pas ouvrir deux pilotes simultanément.
Pour « ce jour-là », « où en étais-je » ou « reprendre », commencer par agenda (jour local AAAA-MM-JJ, recherche, en_attente ou imports). Distinguer estimations, durées réelles et témoignages. Éviter les doubles comptes entre bilans, témoins et journaux. agenda_noter enregistre un retour explicite et sa suite. agenda_terminer clôt uniquement une étape confirmée. Rouvrir un dessin n’autorise pas sa mise en mouvement.
''' +s[b:]
a=s.index('6. Sur demande')
b=s.index('7. noter_essai')
s=s[:a]+'''6. Sur demande explicite, essai_releve fait un petit aller-retour à vide avec deux logements vides et accord local. Pour chaque opération sur papier, vérifier le montage et valider_travail dans la même session. executer_perimetre fait le tour du rectangle feutre relevé. executer_essai prépare un carré de 3 mm sur une chute du même format. executer_travail prépare le dessin complet. Ces trois appels ouvrent un panneau local, exclusivement pour papier_feutre 1/1/1. Aucun mouvement avant accord opérateur, seconde confirmation avant tout tracé. Ne jamais automatiser ces accords. Un seul usage du plan. surveiller_travail suit le dernier panneau, compte les étapes ou traits confirmés, et indique le temps restant estimé. Un signal périmé, une erreur ou une annulation imposent une vérification physique. La vue du parcours est reconstruite, pas une télémétrie continue. enregistrer_hauteur consigne une observation déclarée, jamais une mesure déduite.
''' +s[b:]
for p in (skill,src/'SKILL-DOT.md',src/'LISEZ-MOI.txt'):p.write_text(s,'utf8')
p=Path("README.md")
s=p.read_text("utf-8-sig").replace("29 décembre","30 décembre").replace("La version 0.11 regroupe le tableau de bord, les essais et le compteur.","Atelier-Web/server.cjs ouvre une fenêtre Edge locale avec Node.js 22 et les modules natifs. Le harnais réutilise le pilote Python et les confirmations locales. Outils avancés ouvre l’ancienne interface 0.12.").replace("0.4.0","0.6.0")
s=s.split('## Commandes de Dot')[0]+'''## Données et maintenance

Agenda et essais partagés dans Atelier-Voix-Simulation/agenda.sqlite et essais.sqlite. Conserver les deux bases. Le suivi en direct lit progression-dot.json et parcours-dot.json. Les instantanés ne valent pas autorisation. Ne jamais rejouer un ancien travail.
Vérifications hors matériel avec Node.js 22, node Atelier-Web/test-server.cjs et node Atelier-Web/test-singleton.cjs. Le mode --no-open désactive l’USB. La fenêtre normale utilise les options du serveur MCP et un port local dynamique. Un seul lanceur sur le Bureau, sauvegardé avant migration dans sauvegarde-avant-0.5.0.
Interface fondée sur les guides CSS Layout et Responsive Tables de https://github.com/googlechrome/modern-web-guidance.
## Commandes de Dot

| Fonction | Usage |
|---|---|
'''
for name,(meta,fn) in sorted(m.TOOLS.items()):
 s+=f'| `{name}` | {meta["description"].replace("Atelier v0.9","Atelier")} |\n'
p.write_text(s,"utf8")
print("Agenda",len(m.TOOLS["agenda"][1]()),len(m.TOOLS["agenda"][1](en_attente=True)))
