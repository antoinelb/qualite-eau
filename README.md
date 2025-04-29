# Prévision de la qualité de l'eau au Québec

[__Usage__](#usage)
| [__Installation__](#installation)
| [__Données__](#données)
| [__Modélisation__](#modélisation)
| [__Résultats et observations__](#résultats-et-observations)
| [__Suggestions de travaux futurs__](#suggestions-de-travaux-futurs)

Le but de ce projet est de créer une base de données combinant les données publiques disponibles de qualité de l'eau, les débits des différents cours d'eau et la météo.
Les données de qualité sont extraites de [Données Québec](https://www.donneesquebec.ca/recherche/fr/dataset/suivi-physicochimique-des-rivieres-et-du-fleuve), celles de débit de l'[Atlas hydroclimatique du Québec](https://www.cehq.gouv.qc.ca/atlas-hydroclimatique/index.htm) (par l'entremise de Données Québec) et celles de météo du [Service météorologique du Canada](https://api.weather.gc.ca/).

## Usage

La liste des commandes utilisables peut être consultée avec:

`python -m src --help`

et l'information pour une commande spécifique avec, par exemple:

`python -m src run --help`

Pour rouler une ou plusieurs expériences, on lance la commande `run` avec la liste des fichiers de configuration :

`python -m src run config/config_1.yml config/config_2.yml`

Un fichier de configuration par défaut peut être créé avec :

`python -m src create config/"new_config".yml`

où `"new_config"` peut être n'importe quel nom.
Si un fichier existant est donné à cette commande, celui-ci sera simplement mis à jour avec les paramètres manquants et les valeurs de hash mises à jour (qui permettent de déterminer où enregistrer de nouveaux fichies).
À noter que cette mise à jour est aussi faite lorsque l'expérience avec ce fichier de configuration est lancée.

Finalement, un tableau de bord interactif peut aussi être lancé avec :

`python -m src dashboard`

Celui-ci permet de visualiser une carte des stations et d'explorer la valeur dans le temps des variables de celles-ci ainsi que les résultats des différentes expériences.
Ce tableau de bord est une preuve de concept alors il faut s'attendre à certains bogues.

## Installation

Pour installer les librairies nécessaires, rouler :

`pip install -e .`

et pour installer jupyter pour pouvoir utiliser les notebooks :

`pip install jupyter notebook`

Pour le développement, `uv` est utilisé et une fois celui-ci installé avec `pip install uv`, l'environnement virtuel ainsi que les librairies de développement peuvent être installés avec :

`uv sync`

## Données

Les données de qualité sont mesurées mensuellement à différentes stations alors que celles de débit et météo sont quotidiennes.
Le jeu de données est bâti en associant à chaque station de qualité le segment de rivière correspondant ainsi que les trois stations météo les plus proches.
La moyenne pondérée par l'inverse de la distance de chaque station météo est utilisée comme mesure pour chaque variable.
De là, les données quotidiennes de débit et de météo sont aggrégées sur les $k$ jours précédant chaque mesure de qualité de l'eau.
Ce nombre $k$ est paramétrable ainsi que les différentes façons d'aggréger ces données (voir les fichiers de configuration dans `config`).
Ce jeu de données est automatiquement créé lorsqu'une expérience est lancée et tous les fichiers intermédiaires conservés dans `data/data` au besoin.

Selon la quantité de valeurs manquantes, seulement certaines des variables disponibles sont gardées, menant au jeu de données final composé des variables suivantes :
- qualité
    - station_id : code de la station
    - date : date de prise de mesure
    - lat : latitude
    - long : longitude
    - ca (mg/l) : calcium
    - cf (ufc/100 ml) : coliformes fécaux
    - chl-aa (µg/l) : chlorophylle a active
    - cod (mg/l) : carbone organique dissous
    - cond (µs/cm) : conductivité
    - dur (mg/l) : dureté
    - nh3 (mg n/l) : azote ammoniacal (filtré ou non)
    - nox (mg n/l) : nitrates et nitrites (filtré ou non)
    - ntot (mg n/l) : azote total (filtré ou non)
    - od (mg/l) : oxygène dissous
    - odsat (%) : saturation en oxygène dissous
    - p-t-per (mg/l) : phosphore total persulfate
    - ph (ph) : ph
    - ss (mg/l) : solides en suspension (filtré)
    - temp (oc) : température de l'eau
    - turb (utn) : turbidité
- débit
    - superficie\_bassin\_versant : superficie du bassin versant
    - debit\_25e\_perc : 25e percentile du débit modélisé de la journée
    - debit\_50e\_perc : 50e percentile du débit modélisé de la journée
    - debit\_75e\_perc : 75e percentile du débit modélisé de la journée
- météo
    - max\_rel\_humidity : humidité relative maximale de la journée
    - min\_rel\_humidity : humidité relative minimale de la journée
    - max\_temperature : température maximale de la journée
    - min\_temperature : température minimale de la journée
    - mean\_temperature : température moyene de la journée
    - snow\_on\_ground : neige au sol ce jour-là
    - speed\_max\_gust : vitesse maximale du vent ce jour-là
    - total\_snow : neige tombée durant la journée
    - total\_precipitation : précipitation tombée durant la journée
    - total\_rain : pluie tombée durant la journée

Pour chaque variable, il en existera aussi une de la forme `"var"_prec` qui correspond à la valeur précédente de la variable.

Ce jeu de données est séparé en ensemble d'entraînement et ensemble de test soit sur la base du temps (par défaut), c'est-à-dire que les observations les plus récentes sont conservées pour l'évaluation uniquement, ou sur la base des stations, c'est-à-dire qu'un certain nombre de stations sont conservées pour l'évaluation uniquement.
Ce choix ainsi que la proportion d'observations à utiliser pour l'ensemble de test est paramétrisable

## Modélisation
### Pré-traitement
Lors du pré-traitement du jeu de données, plusieurs de ces variables seront délaissées parce qu'elles contiennent trop de valeurs nulles, cette proportion étant paramétrisable.
Les opérations suivantes sont faites lors du pré-traitement, toutes paramétrisables :
- choix des variables prédites
- retrait des variables avec trop de valeurs nulles
- imputation des valeurs nulles (avec la valeur précédente dans le temps, la moyenne ou la médiane)
- normalisation des variables (par station, par mois, les deux ou globalement)
- si la mesure des autres variables de qualité au moment de la prévision peut être utilisée (ceci n'est pas recommandé)
- remplacement des valeurs supérieures à un certain nombre d'écart-types au-dessus de la médiane par ce maximum

Ceci est un pré-traitement très simple qui permet uniquement de se faire une première idée du potentiel de modélisation du jeu de données.
Il devrait être revu et amélioré.

### Prévision
Tout comme le pré-traitement, la partie prévisionnelle est une première preuve de concept pour valider le potentiel prévisionnel du jeu de données.
Les modèles suivants avec les paramètres par défaut ont été testés :
- last : utiliser la valeur du mois précédent comme prévision
- mean : utilisation de la moyenne de la station, la moyenne de toutes les stations pour le mois prédit ou la moyenne de la station à ce mois comme prévision
- linear\_regression : régression linéaire simple
- xgboost : modèle d'arbres de décisions boostés obtenant en général de bonnes performances sur des données tabulaires

## Résultats et observations
Les résultats finaux de la preuve de concept sont disponibles dans le notebook `notebooks/1_preuve_de_concept`, mais quelques observations de ceux-ci et de l'expérimentation ressortent :
- Le remplacement des valeurs extrêmes est nécessaire pour améliorer les résultats et éviter des modèles aberrants pour des modèles linéaires comme la régression linéaire.
- xgboost performe le mieux en général, mais a tendance à sur-entraîner ce qui laisse à croire qu'il pourrait être régularisé et que des effets non linéaires et combinatoires existent.
- La valeur précédente de la variable prédite est systématiquement une des plus importantes ce qui montre le caractère auto-régressif du problème et devrait inciter à essayer des approches de modélisation ou de feature engineering temporelles.
- Relié à cette observation précédente, les modèles simples de prendre la dernière valeur ou la moyenne obtiennent des résultats comparables aux méthodes plus complexes

## Suggestions de travaux futurs
- Vérifier l'effet de différentes périodes d'aggrégation des données quotidiennes
- Optimiser les hyperparamètres des modèles prévisionnels 
- Ajouter plus de moments passés comme variables pour vérifier si l'hypothèse de Markov est valide ou pas (si la dernière observation contient toute l'information nécessaire du passé)
- Tester des modèles interprétables de réseaux de neurones comme des modèles à une seule couche cachée, un Neural Additive Model ou un Neural Basis Model
- Explorer d'autres méthodes de pré-traitement et combinaisons des variables spécifiques au domaine
- Mesurer les performances pour différents quantiles de prévisions. Par exemple, quelle est la performance pour les 10% des observations les plus grandes.
