# Plan de modélisation : valence et arousal sans étiquettes

*Hi!ckathon #7 : AI & Democracy. Document de travail de l'équipe, version du 28/11/2026.*

## En bref

1. **On ne dispose d'aucune étiquette.** Il faut donc construire un *instrument de mesure*, et non un modèle supervisé. C'est la démarche standard en science politique computationnelle (lexiques induits, axes d'embedding), et c'est ce que le jury « démarche scientifique » valorisera.
2. **Les cibles se lisent sur l'échelle 0–1 des normes VAD** : 0 = très négatif / très calme, 1 = très positif / très excité. C'est l'échelle du lexique NRC VAD, dont dérivent déjà 60 de nos features. On prédit donc **sur cette échelle**.
3. **L'architecture comporte trois briques.** (A) un score « features » inspiré de la littérature (mesure latente). (B) un **lexique natif distillé puis étendu par word2vec entraîné de zéro**, par langue, et agrégé par *chunks* comme le suggère le nom de la cible. (C) une combinaison des deux, puis un modèle « élève » (gradient boosting) qui lisse et généralise.
4. **La valence est mesurable depuis le texte, l'arousal beaucoup moins** (Cochrane et al., 2022). Pour l'arousal, on combine le lexique et des indices stylistiques (ponctuation, intensifieurs, confrontation).
5. **La langue est quasi déterminée par la source.** Notre détecteur entraîné de zéro est d'accord avec elle dans 99,94 % des cas, et ses erreurs portent sur des textes de 1 à 3 mots. Il sert à aiguiller vers le bon word2vec et de contrôle qualité, pas de feature.
6. **On valide sans étiquettes** : validité convergente entre briques, groupes connus, stabilité. On utilise un budget de **10 soumissions** planifié, **sans sonder le leaderboard**, ce qui serait interdit (règlement, art. 7 bis v).

---

## 1. Ce que l'on prédit

### 1.1 Définitions
- Le **modèle circomplexe** (Russell, 1980) décrit l'affect sur deux axes continus. La **valence** va du déplaisant au plaisant. L'**arousal** (activation) va du calme à l'excité. Une troisième dimension, la *dominance*, est parfois ajoutée (VAD).
- Les **normes lexicales** notent des mots sur ces axes :
  - ANEW (Bradley & Lang, 1999), échelle 1–9 ;
  - Warriner, Kuperman & Brysbaert (2013), 13 915 lemmes anglais, échelle 1–9 ;
  - **NRC VAD** (Mohammad, 2018), plus de 20 000 mots anglais annotés par *best-worst scaling*, **échelle 0–1**. La v2 de 2025 couvre plus de 55 000 termes.
  - Pour nos autres langues : **FAN**, 1 031 mots français (Monnier & Syssau, 2014), et l'**ANEW italien**, 1 121 mots (Montefinese et al., 2014).
- **Propriété connue** : au niveau des mots, l'arousal a une relation **en V** faible mais régulière avec la valence. Les mots très positifs ou très négatifs sont plus activants (Kuppens et al., 2013), et FAN comme l'ANEW italien retrouvent cette relation quadratique.

### 1.2 Lecture des cibles
`valence_chunks_weighted_mean` et `arousal_chunks_weighted_mean` désignent la **moyenne, pondérée (probablement par la longueur), des scores de segments (« chunks ») du discours**. Ce que l'on en déduit :
- le score de référence a été calculé **segment par segment**, puis agrégé. Notre pipeline doit faire la même chose : découpage en phrases ou fenêtres, score par segment, moyenne pondérée ;
- les valeurs sont dans [0, 1], comme NRC VAD.

### 1.3 Contraintes
| Contrainte | Source | Conséquence |
|---|---|---|
| Modèles pré-entraînés interdits | Règlement, art. 7 | word2vec et fastText **entraînés de zéro sur le corpus** ; pas d'embeddings externes |
| AutoML interdit | art. 7 ter | réglages faits à la main, justifiés |
| Pas de reconstruction des cibles du test | art. 7 bis (v) | le leaderboard sert à **comparer** nos modèles, pas à estimer la moyenne ou la variance des cibles |
| Pas d'attribution nominative d'émotions | art. 7 bis (iv) | masquer les noms ; agréger par source, période ou thème |
| Exécution live sur 10 000 lignes | Student Guide | les artefacts (vocabulaire, word2vec, lexique) sont **pré-entraînés et chargés** ; l'inférence ne fait que des opérations vectorisées |
| 10 soumissions | Student Guide | plan de soumissions (§ 6.3) |

**Questions à poser aux organisateurs** :
1. Quelle est la métrique ? Si elle se fonde sur une corrélation, l'échelle importe peu. Si c'est une RMSE ou une MAE, la calibration devient cruciale.
2. Peut-on télécharger le lexique NRC VAD ? C'est une ressource annotée par des humains, pas un modèle, mais il vaut mieux le confirmer.
3. Les features `glove_mean_*` fournies sont-elles utilisables ?
4. Peut-on utiliser le texte du test (sans étiquettes) pour l'apprentissage non supervisé des embeddings ?

**Notre plan ne dépend d'aucune de ces réponses** : la brique B distille son lexique depuis les features fournies.

---

## 2. Synthèse de la littérature

### 2.1 L'émotion dans les débats parlementaires
| Référence | Ce qu'ils font | Ce qu'on en retient |
|---|---|---|
| **Rheault, Beelen, Cochrane & Hirst (2016)**, *PLOS ONE* | Un siècle de Hansard britannique. Lexique de polarité **induit à partir d'embeddings entraînés sur le corpus** et de quelques mots-graines | Notre brique B. Ils signalent une **sensibilité au choix des graines** et à la taille du corpus, d'où l'importance des tests de stabilité |
| **Cochrane et al. (2022)**, *Political Communication* | Discours de la Chambre des communes du Canada, notés par des humains sur la vidéo et sur le texte. Comparaison des méthodes | **Le texte porte la valence mais pas l'arousal.** Les lexiques induits par embeddings dépassent les autres approches. → Il faut ajouter des indices stylistiques pour l'arousal et être prudents dans nos conclusions |
| **Osnabrügge, Hobolt & Rodon (2021)**, *APSR* | 2 millions de discours (Communes, Irlande). ANEW **étendu par embeddings** en dictionnaire spécifique au domaine | Même recette que nous. Validation par **groupes connus** : plus d'émotion dans les débats très exposés (Questions au Premier ministre) |
| **Gennaro & Ash (2022)**, *Economic Journal* | 6 millions de discours du Congrès américain (1858–2014). **Axe « émotion ↔ raison » construit dans l'espace word2vec** à partir de lexiques affectifs et cognitifs | Brique B5, l'axe d'embedding. La mesure est continue et ne dépend pas de la présence de mots précis |
| **Widmann & Wich (2023)**, *Political Analysis* | Émotions discrètes en allemand (ed8). Comparaison dictionnaire, **embeddings entraînés localement** et transformer | Les approches adaptées au domaine battent les dictionnaires génériques. Les embeddings locaux sont un bon compromis sans modèle pré-entraîné |
| **Proksch, Lowe, Wäckerle & Soroka (2019)**, *LSQ* | Sentiment multilingue dans plusieurs parlements, avec un **dictionnaire traduit automatiquement** | La traduction automatique d'un lexique donne des mesures valides entre langues, ce qui justifie nos features calculées sur traduction. Le biais reste à discuter |
| **Dietrich, Hayes & O'Brien (2019)**, *APSR* | Intensité émotionnelle mesurée par la **hauteur de voix** au Congrès | L'arousal est d'abord un signal **acoustique** : limite de notre approche à écrire dans le papier |
| Algan et al. (2025–2026), slides d'ouverture | Part de discours émotionnels à l'Assemblée passée de 27 % à 40 % ; colère au Congrès | Cadre de la piste 1 et ordres de grandeur pour la validité de face |

### 2.2 Induire des scores affectifs sans annotation
| Méthode | Principe | Usage chez nous |
|---|---|---|
| Turney & Littman (2003) | Orientation d'un mot = association avec des graines positives moins association avec des graines négatives | Base historique, et version minimale de B3 |
| **SentProp** (Hamilton et al., 2016) | Graphe des k plus proches voisins dans un espace d'embeddings **propres au domaine**, puis **propagation** depuis quelques graines. **Intervalles par bootstrap** | B3 : propager le lexique aux mots rares. Le bootstrap donne une confiance par mot |
| **Densifier** (Rothe et al., 2016) | Rotation orthogonale qui concentre une propriété (sentiment) dans une dimension ; produit un lexique continu | B5, variante supervisée par nos scores distillés |
| Recchia & Louwerse (2015) | Prédire valence, arousal et dominance à partir des **cooccurrences avec des mots déjà notés** ; r ≈ 0,82 pour la valence | Il est réaliste d'étendre un lexique par la distribution des mots |
| Buechel & Hahn (2018), NAACL | Régression des dimensions VAD d'un mot à partir de son embedding, **en multi-tâche** (couches partagées), sur 9 langues | B3 : une régression `embedding → (V, A)` multi-sortie, avec un petit réseau entraîné de zéro ou un ridge |

### 2.3 Embeddings entraînés de zéro
- **word2vec** (Mikolov et al., 2013) : skip-gram avec *negative sampling*. Le **sous-échantillonnage des mots fréquents** accélère l'entraînement et améliore les mots rares. La **détection de locutions** traite « loi de finances » comme un seul token.
- **fastText** (Bojanowski et al., 2017) : chaque mot est un sac de n-grammes de caractères, ce qui donne des vecteurs aux **mots hors vocabulaire**. C'est utile pour la morphologie riche du français et de l'italien et pour la live run, qui rencontrera des formes inédites. **Recommandé plutôt que word2vec simple** (gensim `FastText`, entraîné de zéro).
- **SIF** (Arora et al., 2017) : embedding de document = moyenne pondérée par `a / (a + p(w))`, moins la première composante principale. C'est une base simple et difficile à battre, et la pondération sert aussi à agréger les scores de mots.
- **Axes sémantiques** (Kozlowski et al., 2019 ; Gennaro & Ash, 2022) : la différence entre les centroïdes de deux pôles définit une direction, et un document est projeté dessus.

### 2.4 Plusieurs langues
- Un espace d'embeddings par langue, puis un **alignement linéaire** : Mikolov et al. (2013b), Conneau et al. (2018, MUSE, alignement même non supervisé).
- **Nous disposons d'un dictionnaire d'amorce** : `dictionnaire_thematiques_parlement.xlsx` contient environ 500 triplets FR/EN/IT, à compléter par les chaînes identiques (nombres, sigles). Il permet un alignement de Procrustes FR↔EN↔IT, et ce dictionnaire sert aussi à **évaluer** l'alignement.
- Dans notre cas, l'alignement est **optionnel** : les features NRC existent aussi pour la France et l'Italie (calculées sur traduction), donc on peut distiller un lexique natif dans chaque langue (§ 3.2). L'alignement sert alors de **contrôle de cohérence** entre langues et à la comparaison internationale.

### 2.5 Détection de langue
- Cavnar & Trenkle (1994) : profils de n-grammes de caractères. C'est la référence historique, et la méthode est simple, rapide et entraînable de zéro.
- **Notre test** : Naive Bayes multinomial sur des n-grammes de caractères (1–3), étiquettes = langue de la source. **Accord de 99,94 %** sur 300 000 textes tenus à l'écart. Les 183 désaccords sont presque tous des textes très courts : « 1953. », « Excellent. », « Vive Maastricht ! ».
- → **Décision** : `lang` vient de la source (fiable). Le détecteur sert (1) au **contrôle qualité**, (2) à **aiguiller** un texte sans source vers le bon embedding, (3) éventuellement à repérer, phrase par phrase, des **citations** dans une autre langue, ce qui est rare. On n'utilise pas de détecteur pré-entraîné (fastText `lid.176`, langid.py) : ce sont des modèles pré-entraînés, donc interdits.

### 2.6 Combiner des signaux bruités et valider sans vérité terrain
- **Supervision faible** (Snorkel, Ratner et al., 2017) : plusieurs sources de labels bruitées sont combinées par un modèle qui estime leur fiabilité, puis un modèle discriminant est entraîné sur ces labels probabilistes. C'est notre brique C.
- **Validation de mesure** en science politique : validité convergente (des méthodes indépendantes concordent), **groupes connus** (Osnabrügge et al. 2021 : PMQs plus émotionnelles), validité de face (lire les extrêmes).
- **Mini-annotation optionnelle** : le *best-worst scaling* est plus fiable que les échelles de notation (Kiritchenko & Mohammad, 2017). Par exemple, 150 quadruplets de textes **du train** annotés par l'équipe en environ 1 h donnent un petit jeu de validation. Ce ne sont pas des données du test, et c'est un argument fort pour le prix « démarche scientifique ».

---

## 3. Ce que nos données imposent

Les chiffres détaillés sont dans [analyse_donnees.md](analyse_donnees.md).

| Constat | Implication |
|---|---|
| `nrc_V_mean` et `nrc_A_mean` sont sur l'échelle 0–1 mais **très comprimés** : moyenne ≈ 0,56 et écart-type ≈ 0,035 pour V ; ≈ 0,46 et ≈ 0,03 pour A | Faire la moyenne de mots écrase l'émotion du document. La pondération (SIF, intensité) et l'agrégation par chunk réduisent cet écrasement. **L'échelle finale est une décision** à documenter |
| Au niveau document, **r(V, A) ≈ 0** et pas de forme en V (r(A, \|V − 0,5\|) < 0,09) | La relation en V existe au niveau des mots, pas après la moyenne. Il faut modéliser A séparément, sans le déduire de V |
| La stabilité de `nrc_V` dépend de la longueur : r(nrc_V_std, log longueur) = 0,58 ; r(\|V − moyenne\|, log longueur) = −0,50 | Les textes courts donnent des scores extrêmes et peu fiables. Il faut un **rétrécissement bayésien** vers une valeur a priori, en fonction du nombre de mots reconnus |
| Les features B, D, G et H sont calculées sur une **traduction anglaise** qu'on ne reçoit pas. Exemple de dégradation : r(cadrage positif natif, cadrage positif `en_*`) = **0,19 en FR** contre 0,84 en EN | La brique B doit travailler **sur le texte natif**. Le biais de traduction est à discuter dans le papier |
| **Split train/test groupé par texte**, 21 % de formules répétées | Pondérer les formules par l'inverse de leur fréquence ; toute validation se fait en GroupKFold sur `clean_text` |
| Corpus de textes uniques : FR 20,6 M tokens, EN 39 M, IT 24 M ; environ 45 000 à 50 000 mots de fréquence ≥ 5 par langue | Taille suffisante pour fastText en 100–300 dimensions, entraîné en quelques minutes sur CPU par langue |
| Des noms propres apparaissent dans **32 à 38 % des textes français** (« La parole est à M. X »), et le nom de l'orateur ouvre chaque discours US (déjà retiré) | Masquer les noms avant les embeddings (vie privée, art. 7 bis), sinon ils polluent les axes sémantiques |
| Didascalies rares à l'Assemblée (applaudissements 0,9 %), métadonnées d'amendement entre parenthèses (« (Non modifié) ») | Retirer ces métadonnées du texte noté et garder les marqueurs d'applaudissements, d'exclamations et de rires comme indices d'arousal |

---

## 4. Architecture proposée

```
                         ┌───────────────── Brique A : features (mesure latente) ─────────────────┐
x_* (texte + 213 feat.) ─┤                                                                         ├─► C : combinaison ─► modèle élève ─► ŷ ∈ [0,1]
                         └─ preprocess ─► tokens natifs ─► Brique B : lexique distillé + fastText ─┘      (agrément pondéré)   (LightGBM, GroupKFold)
                                      └─► langue (source + contrôle NB)
```

### Brique 0 : baseline (une demi-heure)
`ŷ_V = nrc_V_mean`, `ŷ_A = nrc_A_mean`. C'est la **soumission n° 1** : elle donne le point de référence du leaderboard et elle est déjà sur la bonne échelle.

### Brique A : score « features », à l'image de la littérature
1. **Choisir les indicateurs à partir de la théorie**, sans viser un score :
   - **Valence** : `nrc_V_mean / median / q10 / q90`, `ctx_extreme_positive_fraction` (r = 0,79 avec nrc_V), `ctx_extreme_negative_fraction`, `native_positive/negative_frame_density`, `en_thanks_density`, `en_confrontation_density` (−), `ctx_negation_scope_valence_mean`.
   - **Arousal** : `nrc_A_*`, `ctx_positive/negative_high_arousal_fraction`, `exclamation_density`, `native_exclamation_sentence_fraction`, `en_intensifier_density`, `en_emphasis_density`, `en_confrontation_density`, `repeated_punctuation_density`, `uppercase_word_fraction`, indices d'applaudissements, de rires et d'interruption, `ctx_emotional_run_max`.
2. Standardiser (z-scores robustes), puis **analyse factorielle à un facteur** par construit. Le signe est ancré par `nrc_*_mean`, qui doit charger positivement. On obtient un score latent.
3. **Rétrécissement** vers la moyenne a priori, pondéré par la fiabilité (nombre de mots NRC reconnus), selon la formule `s = (n·x + k·μ)/(n + k)`.
4. **Recalibrage sur l'échelle 0–1** par appariement de quantiles sur la distribution de `nrc_*_mean` des textes longs (choix documenté, réversible).

> On **n'utilise pas** `nrc_D_*` (dominance) comme indicateur : r ≈ 0,54 avec V et 0,59 avec A, ce qui risquerait de mélanger les deux construits.

### Brique B : lexique natif distillé et embeddings entraînés de zéro (cœur du projet)
- **B1. Tokenisation par langue** (§ 7) et entraînement de **fastText** (gensim, de zéro) **par langue** (FR, EN, IT) sur les textes uniques. Paramètres de départ : skip-gram, 200 dimensions, fenêtre 5, `min_count=5`, `sample=1e-4`, 5 epochs. Locutions détectées au préalable (gensim `Phrases`).
- **B2. Distillation d'un lexique natif.** Pour chaque langue, on régresse `nrc_V_mean` (puis `nrc_A_mean`) sur la fréquence relative des mots du document, avec un ridge parcimonieux et des poids `1/fréquence du texte`. Puisque `nrc_V_mean` est par construction une moyenne de scores de mots (sur la traduction), les coefficients **retrouvent un score de valence par mot natif, sur l'échelle NRC**, sans télécharger le moindre lexique.
  - Contrôles : en anglais, les mots attendus doivent ressortir (« *disgraceful* » bas, « *congratulate* » haut). En français, la corrélation avec FAN est possible si les organisateurs autorisent cette ressource.
  - ✅ **Test de faisabilité fait le 28/11** : ridge sur les fréquences relatives, environ 35 000 mots par langue, 240 000 textes uniques, 20 % tenus à l'écart, 30 à 50 s par modèle sur CPU.

    | Langue | r(lexique → `nrc_V_mean`) | r(lexique → `nrc_A_mean`) | Mots les plus bas / hauts (V) |
    |---|---|---|---|
    | EN | **0,94** | **0,93** | *atrocities, disgraceful, funeral* / *thankful, proudly, honoured* |
    | FR | **0,76** | **0,72** | *danger, cruellement, inquiet* / *remercie, généreux, optimiste* |

    L'écart entre EN et FR mesure le **bruit de traduction**. Deux défauts sont à corriger : (1) des scores hors de [0, 1] (quantiles 1 % / 99 % ≈ −0,2 / 1,2), à traiter par une régularisation plus forte, des bornes ou le lissage B3 ; (2) des **noms et sigles** parmi les extrêmes (« polian », « dgccrf »), d'où le masquage des noms (§ 7, étape 2) et un `min_df` plus élevé.
- **B3. Extension par embeddings.** On ajuste une régression `vecteur fastText → (V, A)` sur les mots bien estimés en B2 (fréquents, faible variance bootstrap), à la manière de Buechel & Hahn (2018) ou Recchia & Louwerse (2015). On l'applique aux mots rares et aux mots hors vocabulaire, ce qui lisse le bruit de B2. En variante, propagation SentProp sur un graphe de k plus proches voisins.
- **B4. Score de document « chunks_weighted_mean ».** Découpage en phrases ou en fenêtres d'environ 30 mots, score de chaque segment = moyenne SIF des scores de mots, puis **moyenne des segments pondérée par leur longueur**. On reproduit ainsi la structure de la cible.
- **B5. Axe d'embedding** (Gennaro & Ash ; Densifier). On prend comme pôles les 200 mots les plus hauts et les 200 plus bas de B3, on calcule la direction normalisée et on y projette l'embedding SIF du document. On obtient un second score, presque indépendant du lexique moyen.

### Brique C : combinaison et modèle élève
1. **Combinaison des signaux** : A, B4 et B5, puis `nrc_*_mean` comme ancre. On fait une moyenne de z-scores pondérée par l'accord de chaque signal avec les autres (principe de Snorkel ; un modèle à facteur latent suffit), puis on recalibre sur 0–1.
2. **Modèle élève** : LightGBM (pas de l'AutoML ; hyperparamètres réglés à la main) entraîné à prédire le pseudo-label combiné. Entrées : les 213 features, l'embedding SIF, les drapeaux thématiques, la langue. Validation en **GroupKFold sur `clean_text`**, poids `1/fréquence`. Le modèle élève **généralise et débruite** le pseudo-label, gère les textes courts et tourne vite en live.
3. **Garde-fous** : `clip(0, 1)` ; **pas de normalisation par source** sur la prédiction finale, car elle effacerait les vraies différences entre parlements, l'objet de la piste 2.

### Langue et parlement italien
- Aiguillage : `lang = source → {fr, en, it}`. Le détecteur NB n'intervient que pour les textes sans source ou en contrôle qualité. Les textes de moins de 4 mots restent sur la langue de la source.
- Italia passe par la même chaîne : fastText IT et lexique IT distillé depuis ses propres features NRC. On peut alors comparer **5 parlements** pour le prix International. L'Allemagne n'est pas fournie.

---

## 5. Frugalité, robustesse, équité (section III du papier)
- **Frugal** : tout tourne sur CPU. fastText ≈ 5–10 min par langue, le ridge en quelques minutes, LightGBM en environ 10 min. Inférence : 10 000 lignes en moins de 30 s (artefacts chargés, opérations vectorisées).
- **Robuste** : bootstrap des graines et des lexiques (intervalles par mot et par document), stabilité selon la longueur, GroupKFold.
- **Équité et biais** : biais de traduction FR (§ 3), biais de période (les parlements ne couvrent pas les mêmes années), formules procédurales, noms masqués. Les résultats sont présentés par **source, période et thème**, jamais par élu nommé (art. 7 bis iv).

---

## 6. Validation et soumissions

### 6.1 Validation interne, sans étiquettes
| Test | Attendu |
|---|---|
| Validité convergente : corrélations entre A, B4, B5 et `nrc_*` | r > 0,5 pour la valence ; plus faible pour l'arousal (cohérent avec Cochrane et al.) |
| Groupes connus | « Très bien ! », « Bravo ! », applaudissements : V et A élevés ; « (Non modifié) » et formules procédurales : neutres ; débats houleux (exclamations) : A élevé |
| Validité de face | Lire les 20 discours les plus hauts et les 20 plus bas par source |
| Stabilité | Corrélation entre deux graines ou deux bootstraps > 0,9 |
| Mini-annotation BWS (optionnelle) | Spearman avec le jugement humain |

### 6.2 Le leaderboard
Il sert à **comparer des modèles complets**, pas à sonder les cibles. Par exemple, soumettre des constantes pour en déduire la moyenne ou la variance des cibles du test serait une forme de reconstruction, interdite par l'art. 7 bis (v). On s'en abstient.

### 6.3 Plan des 10 soumissions
| N° | Soumission | But |
|---|---|---|
| 1 | Baseline `nrc_*_mean` | point de référence |
| 2 | Brique A | les features apportent-elles quelque chose ? |
| 3 | Brique B4 (lexique natif + chunks) | le texte natif aide-t-il ? |
| 4 | Combinaison C1 | gain de l'ensemble |
| 5 | Modèle élève C2 | gain du débruitage |
| 6–8 | Variantes de la meilleure (échelle, rétrécissement, agrégation par chunk) | ajustements |
| 9–10 | Réserve, dont la soumission finale | — |

---

## 7. Vérification du preprocess : étapes à ajouter

Le preprocess actuel (sans état : dates, normalisation, nom de l'orateur US, drapeaux, thèmes) **suffit pour la brique A et le modèle élève**. Pour la brique B, il manque les étapes suivantes.

| # | Étape | Pourquoi | Où | Priorité |
|---|---|---|---|---|
| 1 | **Tokeniseur par langue** : minuscules, élisions FR et IT (`l'avis` → `l'` + `avis`), mots composés à tiret, nombres → `<NUM>` | fastText et distillation | `transform` (sans état) | 🔴 |
| 2 | **Masquage des noms** : `M./Mme/Monsieur/Madame/Mr/Mrs/Ms + Majuscule…` → `<PER>` (32–38 % des textes FR) | vie privée (art. 7 bis) et axes sémantiques non pollués | `transform` | 🔴 |
| 3 | **Retrait des métadonnées non orales** : « (Non modifié) », « (suite) », sigles de groupe entre parenthèses ; placeholders vidéo | le score doit porter sur la parole. Les marqueurs d'applaudissements, d'exclamations et de rires sont **conservés à part** comme indices d'arousal | `transform` | 🟠 |
| 4 | **Segmentation en phrases ou chunks** avec abréviations (`M.`, `Mme`, `Mr.`, `hon.`, `H.R.`, `art.`) | agrégation « chunks_weighted_mean » (B4) | `transform` | 🔴 |
| 5 | **Détecteur de langue NB** (n-grammes de caractères) et colonnes `lang_detected`, `lang_conf` | aiguillage et contrôle qualité | `fit` (artefact) + `transform` | 🟡 |
| 6 | **Poids `1/fréquence du texte`** et corpus dédoublonné | split groupé par texte ; éviter que 21 000 copies dominent | `fit` | 🔴 |
| 7 | **Export d'un corpus tokenisé** par langue (`data_clean/corpus_{fr,en,it}.txt`) | entraînement de fastText | `fit` | 🔴 |
| 8 | **Séparation fit / transform** et dossier `artifacts/` (vocabulaire, détecteur, fastText, lexiques, échelles) | la live run charge les artefacts et ne réentraîne rien | architecture | 🔴 |
| 9 | Détection de locutions (gensim `Phrases`) | « loi de finances », « *Prime Minister* » | `fit` | 🟡 |
| 10 | Ajouter `gensim` (4.4.0, compatible numpy 2.5, testé) et `lightgbm` à `requirements.txt` | dépendances | — | 🔴 |

Rien de tout cela n'écrit dans `data/` : les sorties vont dans `data_clean/` et `artifacts/`, ce dernier étant à ajouter au `.gitignore` s'il est volumineux.

---

## 8. Organisation proposée (samedi → dimanche 16 h)
| Créneau | Tâche |
|---|---|
| Sam. matin | Questions aux organisateurs · soumission n° 1 · preprocess étapes 1–4 et 6–8 |
| Sam. après-midi | fastText × 3 langues · distillation B2 · brique A |
| Sam. soir | B3–B5 · validation interne · soumissions 2–3 |
| Dim. matin | Combinaison C · modèle élève · soumissions 4–5 · analyses pistes 1 et 2 (thèmes, parlements) |
| Dim. 12 h–16 h | Gel du code · test live sur `sample_x_test` · papier de 2 pages, White Book, page web, vidéo |

---

## Références
- Arora, Liang & Ma (2017). *A Simple but Tough-to-Beat Baseline for Sentence Embeddings*. ICLR. [lien](https://mlanthology.org/iclr/2017/arora2017iclr-simple)
- Bojanowski, Grave, Joulin & Mikolov (2017). *Enriching Word Vectors with Subword Information*. TACL 5. [lien](https://aclanthology.org/Q17-1010/)
- Bradley & Lang (1999). *Affective Norms for English Words (ANEW)*. Technical report, Univ. of Florida.
- Buechel & Hahn (2017). *EmoBank*. EACL. [lien](https://aclanthology.org/E17-2092/)
- Buechel & Hahn (2018). *Word Emotion Induction for Multiple Languages as a Deep Multi-Task Learning Problem*. NAACL. [lien](https://aclanthology.org/N18-1173/)
- Cavnar & Trenkle (1994). *N-Gram-Based Text Categorization*. SDAIR. [pdf](https://www.let.rug.nl/vannoord/TextCat/textcat.pdf)
- Cochrane, Rheault, Godbout, Whyte, Wong & Borwein (2022). *The Automatic Analysis of Emotion in Political Speech Based on Transcripts*. Political Communication 39(1). [pdf](https://ccochrane.github.io/assets/AutomaticAnalysis-POLCOM-asSubmitted.pdf)
- Conneau, Lample, Ranzato, Denoyer & Jégou (2018). *Word Translation Without Parallel Data*. ICLR. [lien](https://arxiv.org/abs/1710.04087)
- Dietrich, Hayes & O'Brien (2019). *Pitch Perfect: Vocal Pitch and the Emotional Intensity of Congressional Speech*. APSR 113(4). [lien](https://ideas.repec.org/a/cup/apsrev/v113y2019i4p941-962_5.html)
- Gennaro & Ash (2022). *Emotion and Reason in Political Language*. Economic Journal 132(643). [lien](https://ideas.repec.org/a/oup/econjl/v132y2022i643p1037-1059..html)
- Hamilton, Clark, Leskovec & Jurafsky (2016). *Inducing Domain-Specific Sentiment Lexicons from Unlabeled Corpora*. EMNLP. [lien](https://aclanthology.org/D16-1057)
- Kiritchenko & Mohammad (2017). *Best-Worst Scaling More Reliable than Rating Scales*. ACL.
- Kozlowski, Taddy & Evans (2019). *The Geometry of Culture*. American Sociological Review.
- Kuppens, Tuerlinckx, Russell & Barrett (2013). *The Relation Between Valence and Arousal in Subjective Experience*. Psychological Bulletin 139(4). [pdf](https://fac.ppw.kuleuven.be/okp/_pdf/Kuppens2013TRBVA.pdf)
- Mikolov, Sutskever, Chen, Corrado & Dean (2013). *Distributed Representations of Words and Phrases and their Compositionality*. NeurIPS. [lien](https://arxiv.org/abs/1310.4546)
- Mohammad (2018). *Obtaining Reliable Human Ratings of Valence, Arousal, and Dominance for 20,000 English Words*. ACL. [lien](https://aclanthology.org/P18-1017/) · v2 (2025) : [lien](https://arxiv.org/abs/2503.23547v1) · [page du lexique](https://www.saifmohammad.com/WebPages/nrc-vad.html)
- Monnier & Syssau (2014). *Affective Norms for French Words (FAN)*. Behavior Research Methods 46(4). [lien](https://hal.archives-ouvertes.fr/hal-03063283)
- Montefinese, Ambrosini, Fairfield & Mammarella (2014). *The adaptation of ANEW for Italian*. Behavior Research Methods 46(3).
- Osnabrügge, Hobolt & Rodon (2021). *Playing to the Gallery: Emotive Rhetoric in Parliaments*. APSR 115(3). [lien](https://researchonline.lse.ac.uk/id/eprint/111019)
- Proksch, Lowe, Wäckerle & Soroka (2019). *Multilingual Sentiment Analysis: A New Approach to Measuring Conflict in Legislative Speeches*. LSQ 44(1). [lien](https://kups.ub.uni-koeln.de/15778/)
- Ratner et al. (2017). *Snorkel: Rapid Training Data Creation with Weak Supervision*. PVLDB 11(3). [lien](https://arxiv.org/abs/1711.10160v1)
- Recchia & Louwerse (2015). *Reproducing Affective Norms with Lexical Co-occurrence Statistics*. QJEP 68(8). doi:10.1080/17470218.2014.941296 · [notice](https://research.tilburguniversity.edu/en/publications/reproducing-affective-norms-with-lexical-co-occurrence-statistics/)
- Rheault, Beelen, Cochrane & Hirst (2016). *Measuring Emotion in Parliamentary Debates with Automated Textual Analysis*. PLOS ONE 11(12). [pdf](https://ccochrane.github.io/assets/Rheault_2016_PLOS.pdf)
- Rothe, Ebert & Schütze (2016). *Ultradense Word Embeddings by Orthogonal Transformation*. NAACL. [lien](https://aclanthology.org/N16-1091/)
- Russell (1980). *A Circumplex Model of Affect*. Journal of Personality and Social Psychology 39(6).
- Turney & Littman (2003). *Measuring Praise and Criticism*. ACM TOIS 21(4).
- Warriner, Kuperman & Brysbaert (2013). *Norms of Valence, Arousal, and Dominance for 13,915 English Lemmas*. Behavior Research Methods 45(4).
- Widmann & Wich (2023). *Creating and Comparing Dictionary, Word Embedding, and Transformer-Based Models to Measure Discrete Emotions in German Political Text*. Political Analysis 31(4). [lien](https://www.cambridge.org/core/journals/political-analysis/article/creating-and-comparing-dictionary-word-embedding-and-transformerbased-models-to-measure-discrete-emotions-in-german-political-text/2DA41C0F09DE1CA600B3DCC647302637)
