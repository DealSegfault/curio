# Reprise sur une autre machine

## Installation Windows

Cloner le dépôt avec Git. Installer Python 3, Node.js 22 et Inkscape. Le serveur
MCP et le tableau de bord utilisent les chemins configurés dans les scripts.
Adapter les chemins locaux de Python/Inkscape et du dossier du projet si nécessaire.
Le lanceur Atelier-Web/lancer.vbs ouvre l’interface locale.

Depuis la racine, vérifier hors matériel avec :

    node Atelier-Web/test-server.cjs
    node Atelier-Web/test-singleton.cjs
    cd Atelier-Voix-Simulation
    python -m unittest discover

Consulter Atelier-Voix-Simulation/LISEZ-MOI.txt et SKILL-DOT.md pour les
prérequis du harnais. Les essais physiques nécessitent les validations locales
prévues par le harnais. Aucun ancien travail ne doit être rejoué automatiquement.

## Données locales

Ce dépôt est public. Les bases SQLite, exports de conversations, journaux privés,
configurations personnelles, caches, photos de transfert et outils tiers installés
sont exclus. Pour retrouver les données de travail, transférer séparément par un
canal privé les bases agenda.sqlite, essais.sqlite et mesures-a4.sqlite du dossier
Atelier-Voix-Simulation, après arrêt des processus qui les utilisent. Transférer
aussi les données privées nécessaires de Distillation-Dot (inbox, batches, review)
par un canal privé. Conserver les journaux de progression et témoins stop suivis
dans le dépôt. Ces fichiers ne constituent aucune autorisation de mouvement.

Les outils Ghidra/JDK et les dépendances Python et Node ne sont pas inclus.
Pour les scripts de diagnostic work/rea-cli, installer les dépendances avec
npm ci dans ce dossier. Pour Distillation-Dot, installer tiktoken dans un
environnement Python et créer inbox, batches, review et tokenizer. Le cache
du tokenizer doit être disponible pour fonctionner hors ligne.

