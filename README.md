# 2N Mobilité — v0.1.8 (build 0009)

Première version du socle : fil PRIM, collecte 300 s, actualisation manuelle limitée, recherche, modes, gravité, historique SQLite, PWA responsive. Aucun mode trajet. Source IDFM, [documentation](https://prim.iledefrance-mobilites.fr/fr/apis/idfm-disruptions_bulk).

## Installation VPS2
Préparer DNS idf.deuzenne.net vers VPS2 et autorisation Authelia2 pour cet hôte. Vérifier entrypoint websecure, resolver le et réseau web. Exécuter avec un compte habilité Docker/root :
```sh
git clone https://github.com/deuzenne/gpt-2n-idf.git /srv/homelab/2n-idf
cp /srv/homelab/2n-idf/.env.example /srv/homelab/2n-idf/.env
chmod 600 /srv/homelab/2n-idf/.env
```
Renseigner localement PRIM_API_KEY (ne pas publier la clé). PRIM_URL est facultative : par défaut https://prim.iledefrance-mobilites.fr/marketplace/disruptions_bulk/disruptions/v2. Une valeur vide utilise également cette URL. L’ancien chemin de base seul est automatiquement converti vers /disruptions/v2. Puis :
```sh
sudo bash /srv/homelab/2n-idf/deploy.sh
```
Pour mise à jour : git -C /srv/homelab/2n-idf pull --ff-only puis le même script. Les données persistent dans /srv/datalab/2n-idf.

## Tests
pip install -r requirements.txt ; python -m unittest discover -s tests
Le modèle JSON PRIM v2 est fondé sur la réponse réelle du 4 décembre 2026 : disruptions, lines[].impactedObjects[].disruptionIds et lastUpdatedDate. Le mapping relie aussi les perturbations d'arrêt à leur ligne parente et déduplique les associations. Validation complète en production encore requise. L'historique conserve le dernier état de chaque incident disparu du flux, pas toutes les révisions. Les lignes sont identifiées par le flux ; couleurs officielles, pictogrammes et référentiel complet restent à intégrer. L'icône SVG est une déclinaison provisoire ; remplacer par le PNG choisi pour Apple.
## Roadmap
v0.2 : favoris, matrice horaire et zones, Web Push iPhone et Mac, anti-spam. v1.0 : Raccourcis, briefing et statistiques. Pas de mode trajet.

## Permissions Docker
L'image normalise les droits de lecture du code et des fichiers statiques, même si le checkout Git a été créé sous umask 0077. Une vérification au build s'exécute avec UID/GID 10001. Aucun changement de droits du fichier .env ou du volume persistant.

## Diagnostic PRIM
Depuis l'interface, ouvrir Diagnostic PRIM puis Copier le diagnostic. Ce rapport en mémoire utilise la dernière collecte normale (pas de requête supplémentaire), indique le statut HTTP, les clés racine, les types, les tailles et un extrait borné. Aucun en-tête d'authentification, aucune clé API, aucune écriture du rapport sur disque. Si aucun échantillon n'est disponible, actualiser le trafic puis relire. Le diagnostic reste derrière Authelia.

## Copier un événement
Chaque carte, dans le fil ou l'historique, dispose d'une icône Copier (deux feuilles superposées) alignée à droite de la première ligne (badges des lignes et gravité/cause), sans ligne supplémentaire. Le texte brut contient les lignes associées, le titre et le message sans balises HTML, sans URL ni données techniques ajoutées. En cas de refus du presse-papiers, une sélection manuelle reste disponible. L'optimisation du healthcheck est reportée à v0.1.9.
