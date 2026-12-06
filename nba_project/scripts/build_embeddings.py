"""Give every player in data/nba_player_dataset.csv a 6-D embedding for the ML win predictor.

The original 54 "legend" embeddings (trained offline together with ml/models/nba_win_predictor.pth)
are kept exactly as they are. For every other player, a ridge regression fitted on those 54 maps
his career stat profile into the same 6-D space, so the existing PyTorch model can score him.
Run from nba_project/ after scripts/build_dataset.py:  python scripts/build_embeddings.py
"""
import csv
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent.parent
EMB = HERE / "ml" / "legend_embeddings.csv"
DATA = HERE / "data" / "nba_player_dataset.csv"
FEATURES = ["points_per_game", "rebounds_per_game", "assists_per_game", "steals_per_game", "blocks_per_game",
            "turnovers_per_game", "true_shooting_pct", "usage_rate", "offensive_rating", "defensive_rating",
            "three_pct", "net_rating", "minutes_per_game"]
DIMS = [f"embed_{i}" for i in range(1, 7)]


def career_profile(df: pd.DataFrame) -> pd.DataFrame:
    # Games-weighted career averages, so a short injured season counts less.
    w = df["games"]
    prof = df[FEATURES].mul(w, axis=0).groupby(df["player_name"]).sum().div(w.groupby(df["player_name"]).sum(), axis=0)
    return prof


def main() -> None:
    data = pd.read_csv(DATA)
    legends = pd.read_csv(EMB)
    legends = legends[legends["player_name"].isin(data["player_name"])]
    # Keep only the hand-trained legends as the regression targets (drop rows added by an earlier run).
    if "source" in legends.columns:
        legends = legends[legends["source"] == "trained"]
    prof = career_profile(data)
    mu, sd = prof.mean(), prof.std().replace(0, 1)
    z = (prof - mu) / sd

    X = np.c_[z.loc[legends["player_name"]].values, np.ones(len(legends))]
    Y = legends[DIMS].values
    lam = 3.0
    reg = lam * np.eye(X.shape[1])
    reg[-1, -1] = 0  # don't shrink the intercept
    W = np.linalg.solve(X.T @ X + reg, X.T @ Y)
    fit = X @ W
    r2 = 1 - ((Y - fit) ** 2).sum() / ((Y - Y.mean(0)) ** 2).sum()
    print(f"ridge fit on {len(legends)} trained embeddings: R^2 = {r2:.2f}")

    rows = [{**{d: f"{v:.6f}" for d, v in zip(DIMS, r[DIMS])}, "player_name": r["player_name"],
             "cluster": r["cluster"], "source": "trained"} for _, r in legends.iterrows()]
    known = set(legends["player_name"])
    others = [n for n in z.index if n not in known]
    pred = np.c_[z.loc[others].values, np.ones(len(others))] @ W
    centroids = legends.groupby("cluster")[DIMS].mean()
    for name, vec in zip(others, pred):
        cluster = int(((centroids.values - vec) ** 2).sum(1).argmin())
        rows.append({**{d: f"{v:.6f}" for d, v in zip(DIMS, vec)}, "player_name": name,
                     "cluster": centroids.index[cluster], "source": "projected"})
    with open(EMB, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=DIMS + ["player_name", "cluster", "source"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} embeddings ({len(known)} trained, {len(others)} projected)")


if __name__ == "__main__":
    main()
