# Carnet de gardien

Un carnet de suivi pour gardien de but amateur, pensé pour le téléphone : après chaque match, on note ses frappes subies, ses arrêts et ses buts encaissés, et le carnet calcule xG, xGOT et buts évités avec un modèle calé sur de vrais tirs professionnels.

## Les deux applis

| Appli | Fichier | À quoi elle sert |
|---|---|---|
| **Carnet de gardien** | [`index.html`](index.html) | Suivi de tes matchs de gardien : saisie, bilan, carte des arrêts, stats par adversaire, sauvegarde |
| **xG et xGOT du match** | [`xg/index.html`](xg/index.html) | Calcul de l'xG et de l'xGOT de toutes les frappes d'un match, des deux côtés, avec import FotMob |

Chaque appli tient dans un seul fichier HTML, sans installation ni serveur.

## Ce que fait le Carnet de gardien

- **Saisie d'un match** : adversaire (proposé à partir des équipes déjà rencontrées), score, frappes cadrées, buts encaissés, penaltys, minutes, note, points à travailler.
- **Frappes subies en 4 étapes** : d'où part le tir, où il arrive dans la cage, issue et technique d'arrêt (capté, détourné, repoussé…), puis détails facultatifs (passe, défenseurs, puissance, déviation, tir masqué, ta position et ton placement précis).
- **Fiches de but** créées automatiquement pour chaque but, avec zone, type d'action et distance ; tu ajoutes ta responsabilité.
- **Bilan** : « Performances de la saison » en mode Total ou Par 90 min, avec des barres qui te placent parmi 81 vrais gardiens pros (niveau Pro) ou selon des repères Régional / District.
- **Arrêts** : carte des tirs cadrés (vue cage ou terrain), détail de chaque tir avec trajectoire, filtres, % d'arrêts par zone de la cage, analyse des buts encaissés.
- **Stats de gardien** : buts évités, % d'arrêts attendu et écart au % attendu, écart moyen au placement idéal (bissectrice), ballons captés, repoussés dans l'axe…
- **Par adversaire**, **historique**, **résumé à copier pour le coach**, **import CSV**, **sauvegarde complète** (fichier JSON) et restauration.
- **Effacer l'historique** : sélection de plusieurs matchs ou effacement de la saison choisie / de tout l'historique, avec 10 secondes pour annuler.
- **Export CSV** (Excel, Google Sheets, Numbers) : une ligne par match ou une ligne par frappe subie, pour la sélection ou tous les matchs ; téléchargement, partage depuis le téléphone ou copie du texte.

## Le modèle xG / xGOT

Les coefficients sont calés par régression logistique sur **36 583 tirs de 1 451 matchs** des données ouvertes StatsBomb : Premier League, Serie A et Ligue 1 2015-16, Coupes du monde 2018 et 2022, Euros 2020 et 2024, CAN 2023, Copa América 2024.

- **xG** (qualité de l'occasion) : angle de vue du but, distance, surface (pied, tête, talonnade, autre), situation (jeu placé, contre, coup de pied arrêté, coup franc direct, penalty), dernière passe, face-à-face, nombre de défenseurs entre le tireur et le but.
- **xGOT** (après la frappe, tirs cadrés seulement) : xG + point d'arrivée dans la cage (11 993 tirs cadrés), déviation, tir masqué, et la distance entre le gardien et le trajet du ballon quand elle est connue.
- **Validation** sur des matchs mis de côté : 803 buts prévus pour 801 marqués (xG), 816 pour 801 (xGOT).
- **Penalty** : 0,76 xG (valeur habituelle des fournisseurs ; 0,725 mesuré sur 657 penaltys).

Restent des estimations (absentes des données) : la puissance de la frappe, le rebond devant le gardien, le pied faible et le calage des niveaux Régional / District.

Les détails et les coefficients sont dans [`modele/`](modele/) :

| Fichier | Rôle |
|---|---|
| `extraire_tirs.py` | Extrait les tirs des événements StatsBomb vers `tirs.csv` |
| `caler_modele.py` | Cale les modèles xG / xGOT et les compare sur des matchs mis de côté |
| `reperes_gardiens_pros.py` | Calcule les stats des gardiens pros (repères des barres « Pro ») |
| `coefficients.json`, `reperes_gardiens_pros.json` | Résultats utilisés dans les applis |

Pour refaire le calcul : télécharger le dépôt [statsbomb/open-data](https://github.com/statsbomb/open-data), puis :

```bash
pip install numpy scikit-learn
export STATSBOMB_DATA=chemin/vers/open-data/data
python modele/extraire_tirs.py
python modele/caler_modele.py
python modele/reperes_gardiens_pros.py
```

## Utilisation et données

- Ouvre `index.html` dans un navigateur, ou active GitHub Pages (Settings › Pages › branche `main`, dossier `/`) pour avoir une adresse web.
- Hors de Claude, les matchs sont gardés **dans le navigateur de l'appareil** (localStorage). Pense à faire une **sauvegarde complète** régulièrement ; elle se recharge avec « Restaurer une sauvegarde ».
- Aucune donnée personnelle n'est dans ce dépôt : seulement le code.

## Crédits

Données d'entraînement du modèle : **StatsBomb Open Data** (Hudl StatsBomb), utilisées selon leurs conditions d'utilisation : https://github.com/statsbomb/open-data
