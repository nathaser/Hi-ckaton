"""
Prépare les données de la partie 1 du site à partir des fichiers du hackathon.

Ce que fait le script :
  1. crée docs/scatter_data.js : les points du nuage (un point par discours) ;
  2. affiche dans le terminal 5 extraits pour le jeu "Devinez l'émotion",
     à copier-coller dans docs/data.js (rubrique game).

Utilisation (depuis la racine du repo) :
  python scripts/export_site_data.py \
      --x data/x_train_final.csv \
      --pred predictions_train.csv \
      --truth data/y_train.csv

  --x      fichier des discours (colonnes id, clean_text, date, source)
  --pred   prédictions du modèle (colonnes id + valence + arousal)
  --truth  (optionnel) vraies valeurs, pour le jeu. Sans ce fichier, pas de jeu.
  --game-sources  (optionnel) parlements autorisés pour le jeu, ex. : --game-sources UK US
                  (pour n'avoir que des extraits en anglais)

Adapter les noms de colonnes ci-dessous si besoin.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

VALENCE_COL = "valence_chunks_weighted_mean"   # nom de la colonne valence
AROUSAL_COL = "arousal_chunks_weighted_mean"   # nom de la colonne arousal
MAX_POINTS = 4000                               # au-delà, le site devient lent
EXCERPT_CHARS = 320                             # longueur des extraits du jeu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--x", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--truth")
    ap.add_argument("--out", default="docs/scatter_data.js")
    ap.add_argument("--game-sources", nargs="*", default=None)
    args = ap.parse_args()

    x = pd.read_csv(args.x, usecols=["id", "clean_text", "date", "source"])
    pred = pd.read_csv(args.pred)[["id", VALENCE_COL, AROUSAL_COL]]
    df = x.merge(pred, on="id")
    print(f"{len(df)} discours avec une prédiction.")
    print("Valeurs de 'source' (à reporter dans data.js > parliaments) :")
    print(df["source"].value_counts().to_string(), "\n")

    # 1) Nuage de points : échantillon équilibré entre parlements
    per_source = max(1, MAX_POINTS // df["source"].nunique())
    sample = pd.concat([g.sample(min(len(g), per_source), random_state=0)
                        for _, g in df.groupby("source")])
    points = [{"v": round(float(r[VALENCE_COL]), 4),
               "a": round(float(r[AROUSAL_COL]), 4),
               "s": str(r["source"])} for _, r in sample.iterrows()]
    Path(args.out).write_text(
        "/* Généré par scripts/export_site_data.py */\nwindow.SCATTER = "
        + json.dumps(points, ensure_ascii=False) + ";\n",
        encoding="utf-8")
    print(f"OK : {len(points)} points écrits dans {args.out}")
    print(f"Min/max valence : {df[VALENCE_COL].min():.3f} / {df[VALENCE_COL].max():.3f}")
    print(f"Min/max arousal : {df[AROUSAL_COL].min():.3f} / {df[AROUSAL_COL].max():.3f}")
    print("-> reporter ces bornes dans data.js > emotionScale\n")

    # 2) Jeu : 5 extraits contrastés (un par coin de la carte + un neutre)
    if not args.truth:
        print("Pas de --truth : extraits du jeu non générés.")
        return
    truth = pd.read_csv(args.truth)[["id", VALENCE_COL, AROUSAL_COL]]
    g = df.merge(truth, on="id", suffixes=("_pred", "_true"))
    g = g[g["clean_text"].str.len().between(150, 1500)]
    if args.game_sources:
        g = g[g["source"].astype(str).isin(args.game_sources)]
        print(f"Jeu : {len(g)} discours candidats dans {args.game_sources}")
    if len(g) < 5:
        print("Pas assez de discours pour le jeu avec ces filtres.")
        return
    v, a = g[VALENCE_COL + "_true"], g[AROUSAL_COL + "_true"]
    picks = [
        g.loc[(a - v).idxmax()],                      # négatif et agité
        g.loc[(v + a).idxmax()],                      # positif et agité
        g.loc[(v - a).idxmax()],                      # positif et calme
        g.loc[(-(v + a)).idxmax()],                   # négatif et calme
        g.loc[((v - v.median()).abs() + (a - a.median()).abs()).idxmin()],  # neutre
    ]
    out = []
    for r in picks:
        text = r["clean_text"][:EXCERPT_CHARS].rsplit(" ", 1)[0] + "…"
        out.append({
            "text": text, "source": str(r["source"]), "date": str(r["date"])[:4],
            "truth": {"v": round(float(r[VALENCE_COL + "_true"]), 3), "a": round(float(r[AROUSAL_COL + "_true"]), 3)},
            "pred": {"v": round(float(r[VALENCE_COL + "_pred"]), 3), "a": round(float(r[AROUSAL_COL + "_pred"]), 3)},
        })
    print("=== À coller dans data.js à la place de game: [ ... ] ===")
    print("game: " + json.dumps(out, ensure_ascii=False, indent=2) + ",")
    print("\nRelisez les extraits : choisissez-en d'autres à la main s'ils sont peu parlants.")


if __name__ == "__main__":
    main()
