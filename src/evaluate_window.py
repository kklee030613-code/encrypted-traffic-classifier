"""Session-based cross-validation of the 5-second window classifier.

    python -m src.evaluate_window --data data/full_features.csv

src.train_window reports one split. This script tries every way of holding out
one capture file per app, so the score does not depend on a lucky choice.
Test windows always come from capture files the model has not seen.
"""
import argparse
import itertools

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from src.train_window import make_model
from src.window_features import COLUMNS


def smooth(proba, n=3):
    """Average over the last n windows, as src.live_predict does."""
    return np.array([proba[max(0, i - n + 1):i + 1].mean(axis=0) for i in range(len(proba))])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/full_features.csv")
    args = p.parse_args()

    df = pd.read_csv(args.data, encoding="utf-8-sig").sort_values(["pcap_filename", "window_start_time"])
    labels = sorted(df["app_label"].unique())
    files = [sorted(g.unique()) for _, g in df.groupby("app_label")["pcap_filename"]]
    if min(map(len, files)) < 2:
        p.error("every app needs at least 2 capture files")

    scores, total = [], np.zeros((len(labels), len(labels)), dtype=int)
    for held_out in itertools.product(*files):
        test = df["pcap_filename"].isin(held_out)
        model = make_model().fit(df.loc[~test, COLUMNS], df.loc[~test, "app_label"])
        truth, raw, smoothed = [], [], []
        for _, session in df[test].groupby("pcap_filename"):
            proba = model.predict_proba(session[COLUMNS])
            truth += list(session["app_label"])
            raw += list(model.classes_[proba.argmax(axis=1)])
            smoothed += list(model.classes_[smooth(proba).argmax(axis=1)])
        scores.append([accuracy_score(truth, raw), f1_score(truth, raw, average="macro"),
                       accuracy_score(truth, smoothed), f1_score(truth, smoothed, average="macro")])
        total += confusion_matrix(truth, raw, labels=labels)

    print(f"{len(df)} windows, {df['pcap_filename'].nunique()} capture files, {len(scores)} splits\n")
    table = pd.DataFrame(scores, columns=["accuracy", "macro-F1", "accuracy (3-window)", "macro-F1 (3-window)"])
    print(table.agg(["mean", "std", "min", "max"]).T.round(3).to_string())
    print(f"\nmajority-class baseline accuracy = {df['app_label'].value_counts(normalize=True).max():.3f}")
    share = total / total.sum(axis=1, keepdims=True)
    print("\nshare of each true app's windows (rows = true, columns = predicted), all splits:")
    print(pd.DataFrame(share, index=labels, columns=labels).round(3).to_string())


if __name__ == "__main__":
    main()
