# Analyse des résultats de `data_analysis.ipynb` et analyses complémentaires

*Hi!ckathon #7. Document de travail de l'équipe, version du 28/11/2026.*

Ce document reprend les résultats du notebook ([preprocess/data_analysis.ipynb](../preprocess/data_analysis.ipynb)), les complète par des analyses lancées le 28/11 (sections 2 et 3) et liste les analyses à faire ensuite (section 4). Les choix de modélisation qui en découlent sont dans [plan_modelisation.md](plan_modelisation.md).

---

## 1. Ce que dit le notebook

### 1.1 Fichiers et sortie attendue
| Fichier | Lignes | Rôle |
|---|---|---|
| `x_train_final` | 869 896 | texte + 214 features, **sans cible** (la tâche est non supervisée) |
| `x_test_final` | 372 812 | à prédire |
| `y_test_zero` | 372 812 | format de soumission : `id`, `valence_chunks_weighted_mean`, `arousal_chunks_weighted_mean` (dans [0, 1]) |
| `sample_x_test` | 10 000 | tiré **du train**, format test → répétition de la code assessment |
| `x_Italia` | 438 394 | Parlement italien 2006–2022, sans `id` ni `source` ; 226 dates manquantes |
| `Features_dictionary_EN_FR` | 342 entrées | 214 fournies ; les familles E et I (TF-IDF/SVD, 128 colonnes) sont absentes |
| `dictionnaire_thematiques_parlement` | 10 × 50 termes | FR/EN/IT, termes polysémiques signalés |

### 1.2 Structure
- **Aucune valeur manquante** dans le train et le test, ids uniques et contigus (train 0–869 895, test 869 896–1 242 707).
- Les **4 sources sont exactement équilibrées** (217 474 lignes chacune en train, 93 203 en test), avec un split 70/30.
- Les **périodes diffèrent** : UK 1988–2019, US 1993–2024, Sénat 1996–2026, Assemblée 2007–2024. Toute comparaison temporelle entre parlements doit en tenir compte.
- 3 dates invalides (`2015-00-26`) : l'année est conservée, le mois mis à NaN.

### 1.3 Texte
- Les textes sont plafonnés à environ 2 700 caractères. Médiane : 92 caractères à l'Assemblée, 66 au Sénat, 397 au Royaume-Uni, 218 aux États-Unis. **Les discours français sont beaucoup plus courts**, à cause des interventions procédurales.
- 5 % des textes ont 3 mots ou moins.
- **21,5 % des lignes du train sont des formules répétées** (18 169 textes distincts ; 39 % au Sénat). Exemples : « Quel est l'avis du Gouvernement ? » (21 190 fois), « Favorable. », « Bravo ! ».
- **Le split est groupé par texte** : aucun texte n'est commun au train et au test. « Très bien ! » apparaît 8 185 fois dans le test et jamais dans le train. C'est ce qui explique les petits écarts de distribution entre train et test (jusqu'à 0,17 écart-type, par exemple 12,4 % contre 8,4 % de phrases interrogatives). Une fois le train dédoublonné, ces écarts se réduisent.
- Les discours US commencent par le nom de l'orateur : il est retiré au preprocessing (99,7 % des cas).

### 1.4 Features
- 8 features binaires, 49 très asymétriques (|skew| > 10), essentiellement des densités souvent nulles.
- 10 paires presque redondantes (|r| > 0,98). Une seule est une copie exacte : `ctx_high_arousal_fraction` = `nrc_A_fraction_above_060`, retirée au preprocessing.
- Les familles B, D, G et H sont calculées sur une **traduction anglaise non fournie**.

### 1.5 Proxys d'émotion (NRC)
- Valence lexicale moyenne : **FR ≈ 0,55**, UK ≈ 0,57, US ≈ 0,58, Italie ≈ 0,57.
- Point d'exclamation présent dans **23 % des textes FR contre 0,2–0,3 % en UK/US**. C'est surtout une différence de **convention de transcription**, pas forcément d'émotion. À traiter comme un biais de source.
- Thèmes : **deux tiers des discours n'en mentionnent aucun**. International et défense ressortent plus aux États-Unis (11,5 %), institutions et démocratie partout (9 à 13 %).

---

## 2. Analyses complémentaires lancées le 28/11

### 2.1 Relation valence ↔ arousal (proxys NRC, textes de 10 mots ou plus)
| Source | r(V, A) | r(A, \|V − 0,5\|) | V moyen (écart-type) | A moyen (écart-type) |
|---|---|---|---|---|
| Assemblée | +0,05 | +0,08 | 0,557 (0,039) | 0,464 (0,034) |
| Sénat | +0,07 | +0,07 | 0,550 (0,037) | 0,457 (0,033) |
| UK | −0,04 | −0,03 | 0,568 (0,033) | 0,468 (0,026) |
| US | +0,01 | +0,04 | 0,575 (0,038) | 0,471 (0,030) |

- **V et A sont quasi indépendants au niveau document**, et on n'observe pas la forme en V connue au niveau des mots (Kuppens et al., 2013). Faire la moyenne des mots efface cette relation. → Il faut deux modèles distincts, sans dériver A de V.
- Les écarts-types sont **minuscules** (environ 0,03 sur une échelle 0–1), ce qui montre la compression par la moyenne. Le choix d'échelle est donc une vraie décision (voir le plan, brique A, étape 4).

### 2.2 Fiabilité selon la longueur
- r(`nrc_V_std`, log du nombre de mots) = **0,58** ; r(|`nrc_V_mean` − moyenne|, log du nombre de mots) = **−0,50**.
- → **Les textes courts produisent les scores les plus extrêmes**, simplement parce qu'ils contiennent peu de mots. Un rétrécissement vers la moyenne, pondéré par le nombre de mots reconnus, est indispensable.
- 0,76 % des textes n'ont **aucun mot NRC reconnu** et reçoivent la valeur de repli 0,5. Il faut les repérer : leur score n'est pas une mesure.

### 2.3 Qualité de la traduction : corrélation entre feature native et feature `en_*` équivalente
| Paire | Assemblée | Sénat | UK | US |
|---|---|---|---|---|
| négations | 0,59 | 0,40 | 1,00 | 1,00 |
| cadrage positif | **0,19** | **0,18** | 0,83 | 0,85 |
| cadrage négatif | 0,82 | 0,80 | 0,89 | 0,88 |
| « nous » ↔ « *we* » | 0,78 | 0,86 | 1,00 | 1,00 |
| certitude | 0,27 | 0,31 | 0,83 | 0,77 |
| contraste | 0,86 | 0,86 | 0,83 | 0,74 |

- Pour les sources anglaises, native et `en_*` coïncident (r = 1 pour les négations), ce qui valide le calcul. Pour le français, **la traduction dégrade fortement certaines notions** (cadrage positif, certitude).
- → Les features `en_*`, `nrc_*` et `ctx_*` sont **moins fiables en FR** : c'est un argument pour un lexique calculé sur le texte natif, et un biais à écrire dans le papier.
- Couverture NRC moyenne : Assemblée 0,69, Sénat 0,67, UK 0,73, US 0,66, Italie 0,65.

### 2.4 Structure des corrélations (213 features, 150 000 lignes)
- |r| moyen à l'intérieur de chaque famille : NRC 0,32 · surface 0,17 · GloVe 0,17 · ctx 0,13 · native 0,06 · en 0,04. Les familles `native_` et `en_` sont **peu redondantes**, ce qui en fait des indicateurs indépendants utiles.
- ACP : **58 composantes pour 80 % de la variance, 88 pour 90 %, 114 pour 95 %**. L'information est très dispersée, donc pas de réduction brutale.
- Features les plus corrélées à `nrc_V_mean` (hors `nrc_V_*`) : `ctx_extreme_positive_fraction` (0,79), `nrc_D_mean` (0,54), `ctx_extreme_negative_fraction` (−0,50).
- Features les plus corrélées à `nrc_A_mean` (hors `nrc_A_*`) : **dominance** `nrc_D_*` (jusqu'à 0,60), `ctx_arousal_mean_positive` (0,40), `glove_mean_47` (0,38), `ctx_before_exclamation_arousal_mean` (0,34).
- → La **dominance est corrélée à la fois à V et à A**, ce qui en fait un facteur de confusion. On l'exclut des indicateurs des scores latents.
- → Les indices stylistiques (exclamation, intensifieurs) sont **peu corrélés** à `nrc_A_mean`. Ils apportent donc une information **complémentaire** sur l'arousal, ce qui est cohérent avec Cochrane et al. (2022).

### 2.5 Balisage non oral dans le texte
| Source | parenthèses | applaudissements | exclamations | rires | crochets | noms « M./Mme X » |
|---|---|---|---|---|---|---|
| Assemblée | 6,4 % | 0,9 % | 0,5 % | 0,5 % | 0,1 % | **32 %** |
| Sénat | 1,8 % | 0 % | 0 % | 0 % | 0,1 % | **38 %** |
| UK | 10,8 % | 0 % | 0 % | 0,2 % | 0 % | 0 % |
| US | 14,5 % | 0 % | 0 % | 0,2 % | 3,1 % | 1,8 % |

- Les didascalies ont **en grande partie été retirées par les organisateurs**. En revanche, les parenthèses restantes en FR sont surtout des **métadonnées d'amendement** : « (Non modifié) », « ( suite ) », sigles de groupe comme « (FOST) ». Ce n'est pas de la parole, il faut les retirer du texte noté.
- **Un tiers des textes FR contiennent un nom** : il faut les masquer (vie privée, et éviter que les noms deviennent des mots porteurs d'émotion dans le lexique).

### 2.6 Vocabulaire (textes uniques), faisabilité d'embeddings entraînés de zéro
| Langue | Tokens | Mots distincts | Fréquence ≥ 5 | Fréquence ≥ 20 |
|---|---|---|---|---|
| FR | 20,6 M | 95 905 | 43 608 | 23 597 |
| EN | 39,0 M | 117 729 | 49 205 | 25 462 |
| IT | 24,2 M | 126 940 | 52 024 | — |

- 6 % des tokens FR comportent une élision (`l'`, `d'`, `qu'`), à séparer dans le tokeniseur.
- Avec 20 à 40 M de tokens par langue, on peut entraîner fastText ou word2vec en 100–300 dimensions. Ajouter les textes du test augmenterait le corpus d'environ 40 %, si les organisateurs l'autorisent.

### 2.7 Détection de langue entraînée de zéro
- Naive Bayes sur n-grammes de caractères (1–3), 300 000 textes d'apprentissage, 300 000 de test : **99,94 % d'accord** avec la langue de la source (≈ 4 min).
- Les **183 désaccords** portent presque tous sur des textes de 1 à 3 mots : « 1953. », « Excellent. », « Vive Maastricht ! », « Quelle ignorance ! ».
- → La source donne déjà la langue de façon fiable. Le détecteur sert au contrôle qualité et à l'aiguillage des textes sans source.

### 2.8 Distillation d'un lexique natif (test de faisabilité de la brique B2)
- Un ridge sur les fréquences relatives des mots (≈ 35 000 mots, 240 000 textes uniques, 20 % tenus à l'écart) reproduit `nrc_V_mean` avec **r = 0,94 en EN et 0,76 en FR**, et `nrc_A_mean` avec **r = 0,93 en EN et 0,72 en FR**.
- Les mots extrêmes sont cohérents : *atrocities, disgraceful, funeral* contre *thankful, proudly, honoured* ; « danger, cruellement, inquiet » contre « remercie, généreux, optimiste ».
- Défauts à corriger : scores hors de [0, 1], et des noms ou sigles parmi les extrêmes.

---

## 3. Ce qu'on en conclut pour la modélisation
1. **Deux modèles distincts** pour V et A (indépendants au niveau document).
2. **Rétrécissement selon la longueur** (textes courts peu fiables) et repérage des textes sans mot reconnu.
3. **Travailler sur le texte natif** pour le français (la traduction dégrade les features `en_*`).
4. **Exclure la dominance** des indicateurs latents.
5. **Combiner lexique et style pour l'arousal** (les deux sont peu corrélés, donc complémentaires).
6. **Masquer les noms, retirer les métadonnées** d'amendement, séparer les élisions.
7. **Valider en GroupKFold** sur le texte et pondérer les formules répétées.
8. **Traiter la ponctuation française comme un biais de transcription** quand on compare les parlements.

---

## 4. Analyses complémentaires à mener

Les analyses sont classées par priorité. 🔴 : nécessaire au modèle ; 🟠 : utile au papier et aux pistes ; 🟡 : si le temps le permet.

### 4.1 Corrélations entre features
| Analyse | Pourquoi | Comment | Priorité |
|---|---|---|---|
| **Clustering hiérarchique de la matrice \|r\|** (dendrogramme) | regrouper les features redondantes et choisir un représentant par groupe pour la brique A | `scipy.cluster.hierarchy` sur 1 − \|r\| ; seuil de coupure 0,3 | 🔴 |
| **Corrélations par source** | le paradoxe de Simpson : une corrélation globale peut cacher des corrélations opposées par source | même matrice pour chaque source, différence avec la matrice globale | 🔴 |
| **Corrélations partielles à longueur fixée** | beaucoup de densités dépendent mécaniquement de la longueur | résidus de chaque feature régressée sur `log_n_words`, puis corrélations | 🔴 |
| **Corrélations de Spearman** | 49 features très asymétriques : Pearson est dominé par les valeurs extrêmes | `df.corr("spearman")` sur un échantillon | 🟠 |
| **Information mutuelle** | relations non linéaires (forme en V, seuils) | `mutual_info_regression` entre chaque feature et `nrc_V_mean` / `nrc_A_mean` | 🟡 |

### 4.2 Construction des scores latents
| Analyse | Pourquoi | Comment | Priorité |
|---|---|---|---|
| **Analyse factorielle exploratoire** sur les indicateurs de valence, puis d'arousal | vérifier qu'un seul facteur suffit et lire les saturations | `FactorAnalysis` de sklearn, éboulis des valeurs propres, saturations | 🔴 |
| **Fiabilité selon la longueur** par tranches | calibrer le rétrécissement | variance de `nrc_V_mean` par tranche de `nrc_hit_count` | 🔴 |
| **Groupes connus** | valider sans étiquettes | scores moyens de « Bravo ! », « Très bien ! », applaudissements, « (Non modifié) », formules procédurales | 🔴 |
| **Lecture des extrêmes** par source | validité de face | 20 textes les plus hauts et 20 plus bas | 🟠 |

### 4.3 Biais et comparabilité
| Analyse | Pourquoi | Comment | Priorité |
|---|---|---|---|
| **Biais de traduction** : comparer `nrc_*` FR et lexique natif distillé | quantifier ce que la traduction déforme | corrélation et écart moyen par source | 🟠 |
| **Conventions de transcription** (ponctuation, majuscules) | ne pas confondre convention et émotion | comparer les distributions de `exclamation_present` par source et par période | 🟠 |
| **Effet de période** | les parlements ne couvrent pas les mêmes années | comparaisons restreintes à la période commune (2007–2019) | 🟠 |
| **Italie vs autres** | prix International | distributions de V et A prédites sur la période commune | 🟠 |

### 4.4 Pistes du challenge
| Analyse | Piste | Comment | Priorité |
|---|---|---|---|
| **Émotion par thème et par année**, « au-delà du thème » | 1 | régression : score ~ thème × année + longueur + source ; on lit les interactions | 🟠 |
| **Émotion et interruptions** | 4 | relation entre score d'arousal et indices d'interruption ou d'exclamation, à longueur fixée | 🟡 |
| **Avant / après ChatGPT** (nov. 2022) | 5 | évolution des features stylistiques (longueur des mots, ratio types/tokens, répétitions) par trimestre | 🟡 |
| **Formules répétées** | — | score des formules les plus fréquentes, pour vérifier qu'elles ne biaisent pas les tendances | 🟡 |

### 4.5 Contrôles techniques
| Analyse | Pourquoi | Priorité |
|---|---|---|
| Combien de variance de `nrc_V_mean` les GloVe expliquent-ils (R² d'un ridge) ? | si c'est élevé, les embeddings portent la valence, ce qui conforte la brique B | 🟡 |
| Textes sans mot reconnu : qui sont-ils ? | règle de repli pour leur prédiction | 🟠 |
| Durée de la chaîne complète sur `sample_x_test` | la code assessment est chronométrée | 🔴 |
