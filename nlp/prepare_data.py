"""Разделение вакансий на train / dev / test (по вакансиям, с учётом почти-дубликатов).

Запуск:  python -m nlp.prepare_data --data data/labelstudio_all.json
Файл data/splits.json ФИКСИРУЕТ разбиение: уже распределённые вакансии не двигаются,
поэтому тест остаётся прежним, когда вы добавите вторую половину разметки (запустите снова).
"""
import argparse
import json
import os
import random
from collections import Counter

from .common import LABELS, load_label_studio, tokenize


def shingles(text, k=5):
    w = [t[0].lower() for t in tokenize(text) if t[0].isalnum()]
    return {tuple(w[i:i + k]) for i in range(max(1, len(w) - k + 1))}


def near_duplicate_groups(docs, threshold=0.7):
    """Склеивает вакансии с Jaccard по 5-граммам слов >= threshold в группы (union-find)."""
    sh = [shingles(d["text"]) for d in docs]
    parent = list(range(len(docs)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(len(docs)):
        for j in range(i + 1, len(docs)):
            inter = len(sh[i] & sh[j])
            if inter and inter / len(sh[i] | sh[j]) >= threshold:
                parent[find(j)] = find(i)
    groups = {}
    for i in range(len(docs)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--splits", default="data/splits.json")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--test", type=float, default=0.2)
    ap.add_argument("--dev", type=float, default=0.15)
    a = ap.parse_args()

    docs, rep = load_label_studio(a.data)
    bad = rep.pop("bad_examples", [])
    print("Чтение:", rep)
    if rep.get("fixed_offsets"):
        print(f"  Исправлено смещений из-за эмодзи в тексте: {rep['fixed_offsets']}")
    for tid, expected, got in bad:
        print(f"  Смещение не совпало (задача {tid}): в разметке {expected!r}, а по смещению в тексте {got!r}")
    if bad:
        print("  Такие фрагменты пропускаются. Обычно причина: в тексте вакансии есть эмодзи или редкий символ,"
              " из-за которого Label Studio считает позиции иначе, чем Python. Откройте задачу и разметьте фрагмент заново.")
    splits = {"train": [], "dev": [], "test": []}
    if os.path.exists(a.splits):
        splits = json.load(open(a.splits))
    assigned = {i: s for s, ids in splits.items() for i in ids}

    groups = near_duplicate_groups(docs)
    print(f"Групп почти-дубликатов (размер > 1): {sum(len(g) > 1 for g in groups)}")
    rng = random.Random(a.seed)
    rng.shuffle(groups)
    for g in groups:
        ids = [docs[i]["id"] for i in g]
        known = [assigned[i] for i in ids if i in assigned]
        if known:                      # группа уже частично распределена -> остальные туда же
            part = known[0]
        else:
            x = rng.random()
            part = "test" if x < a.test else "dev" if x < a.test + a.dev else "train"
        for i in ids:
            if i not in assigned:
                assigned[i] = part
                splits[part].append(i)

    json.dump(splits, open(a.splits, "w"), indent=1)
    by_id = {d["id"]: d for d in docs}
    print("\n| Часть | Вакансий | " + " | ".join(LABELS) + " |\n|---|---|" + "---|" * len(LABELS))
    for part, ids in splits.items():
        c = Counter(e[2] for i in ids if i in by_id for e in by_id[i]["entities"])
        print(f"| {part} | {len(ids)} | " + " | ".join(str(c[l]) for l in LABELS) + " |")
    print("\nЕсли в test мало experience (<10): увеличьте --test или удалите data/splits.json и смените --seed.")


if __name__ == "__main__":
    main()
