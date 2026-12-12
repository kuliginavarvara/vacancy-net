"""Технические характеристики для model card: размер, память, время на один текст.
  python -m nlp.model_stats --model models/gliner-vacancies"""
import argparse
import json
import os
import resource
import sys
import time

import backend.predict as bp
from .common import load_label_studio, tokenize


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=bp.MODEL_PATH)
    ap.add_argument("--data", default="data/labelstudio_all.json")
    ap.add_argument("--splits", default="data/splits.json")
    ap.add_argument("--n", type=int, default=20, help="сколько вакансий из dev замерить")
    a = ap.parse_args()

    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(a.model) for f in fs) / 1e6
    bp.MODEL_PATH = a.model
    model = bp.get_model()
    dev = set(json.load(open(a.splits))["dev"])
    docs = [d for d in load_label_studio(a.data)[0] if d["id"] in dev][:a.n]
    t0 = time.time()
    for d in docs:
        bp.extract_spans(model, d["text"])
    sec = (time.time() - t0) / max(1, len(docs))
    div = 1e6 if sys.platform == "darwin" else 1e3            # ru_maxrss: байты на macOS, килобайты на Linux
    words = sum(len(tokenize(d["text"])) for d in docs) / max(1, len(docs))
    print("| Показатель | Значение |\n|---|---|")
    print(f"| Размер модели на диске | {size:.0f} МБ |")
    print(f"| Пик памяти процесса | {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / div:.0f} МБ |")
    print(f"| Время на один текст (в среднем по {len(docs)} вакансиям, ~{words:.0f} слов) | {sec:.2f} с |")


if __name__ == "__main__":
    main()
