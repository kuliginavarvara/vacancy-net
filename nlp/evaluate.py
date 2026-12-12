"""Оценка на dev или test + запись в журнал экспериментов (results/experiments.csv).

  python -m nlp.evaluate --model rules --name baseline_rules --split dev            # простое базовое решение
  python -m nlp.evaluate --model urchade/gliner_multi-v2.1 --name gliner_zero_shot --split dev
  python -m nlp.evaluate --model models/gliner-vacancies --name gliner_ft --split dev --frac 1.0
  python -m nlp.evaluate --model models/gliner-vacancies --name gliner_ft_FINAL --split test --frac 1.0

Подбор настроек только по dev. test запускайте для финальных моделей (и базовых решений) после заморозки данных.
Файлы: results/errors_<name>_<split>.json (пропущенное и лишнее), results/metrics_<name>_<split>.json (включая матрицу ошибок).
"""
import argparse
import csv
import json
import os
import platform
import time
from datetime import date

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")      # убирает предупреждения про fork

from .common import LABELS, load_label_studio, score


def confusion(golds, preds):
    """Матрица «эталон -> предсказание» по пересекающимся фрагментам; '—' = ничего не нашли / лишнее."""
    names = LABELS + ["—"]
    m = {g: {p: 0 for p in names} for g in names}
    for d in golds:
        P = preds.get(d, [])
        hit = set()
        for gs, ge, gl in golds[d]:
            j = next((k for k, (ps, pe, pl) in enumerate(P) if ps < ge and gs < pe), None)
            if j is None:
                m[gl]["—"] += 1
            else:
                hit.add(j)
                m[gl][P[j][2]] += 1
        for k, (_, _, pl) in enumerate(P):
            if k not in hit and not any(ps < ge and gs < pe for gs, ge, _ in golds[d] for ps, pe, _ in [P[k]]):
                m["—"][pl] += 1
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="папка модели, id на HuggingFace или слово rules (простое базовое решение)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--data", default="data/labelstudio_all.json")
    ap.add_argument("--splits", default="data/splits.json")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "train"])
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--frac", default="", help="доля обучающих данных, только для записи в журнал")
    ap.add_argument("--prompts", default="", help="названия классов для готовой модели без дообучения: \"skill=…;conditionals=…;experience=…\"")
    a = ap.parse_args()

    all_docs, _ = load_label_studio(a.data)
    splits = json.load(open(a.splits))
    docs = [d for d in all_docs if d["id"] in set(splits[a.split])]
    if a.model == "rules":
        from .baseline_rules import make_predictor
        predict = make_predictor([d for d in all_docs if d["id"] in set(splits["train"])])
    else:
        from gliner import GLiNER
        from backend.predict import extract_spans
        model = GLiNER.from_pretrained(a.model)
        prompts = dict(p.split("=", 1) for p in a.prompts.split(";") if "=" in p) or None
        predict = lambda text: [(e["start"], e["end"], e["label"]) for e in extract_spans(model, text, a.threshold, prompts)]

    golds, preds, errors = {}, {}, []
    t0 = time.time()
    for d in docs:
        gold, pred = set(d["entities"]), predict(d["text"])
        golds[d["id"]], preds[d["id"]] = sorted(gold), pred
        for kind, items in (("missed", sorted(gold - set(pred))), ("spurious", sorted(set(pred) - gold))):
            for s, e, l in items:
                errors.append({"vacancy": d["id"], "kind": kind, "label": l, "text": d["text"][s:e],
                               "context": d["text"][max(0, s - 60):e + 60]})
    sec = (time.time() - t0) / max(1, len(docs))
    res, conf = score(golds, preds), confusion(golds, preds)

    os.makedirs("results", exist_ok=True)
    json.dump(errors, open(f"results/errors_{a.name}_{a.split}.json", "w"), ensure_ascii=False, indent=1)
    json.dump({"args": vars(a), "metrics": res, "confusion": conf}, open(f"results/metrics_{a.name}_{a.split}.json", "w"),
              ensure_ascii=False, indent=1)
    row = {"date": date.today().isoformat(), "name": a.name, "model": a.model, "split": a.split,
           "threshold": a.threshold if a.model != "rules" else "", "train_frac": a.frac, "docs": len(docs),
           "strict_macro_f1": res["strict"]["macro"]["f1"], "lenient_macro_f1": res["lenient"]["macro"]["f1"],
           "strict_micro_f1": res["strict"]["all"]["f1"],
           **{f"strict_f1_{l}": res["strict"][l]["f1"] for l in LABELS},
           "sec_per_doc": round(sec, 3), "machine": platform.platform()}
    path = "results/experiments.csv"
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)

    print(f"\n{a.name} на {a.split}: {len(docs)} вакансий")
    for mode in ("strict", "lenient"):
        print(f"{mode:8}", {k: v["f1"] for k, v in res[mode].items()})
    print(f"\nГЛАВНАЯ МЕТРИКА (strict macro-F1): {res['strict']['macro']['f1']}")
    print("\nМатрица ошибок (строка = эталон, столбец = что вернула модель; '—' = ничего):")
    names = LABELS + ["—"]
    print("| эталон \\ ответ | " + " | ".join(names) + " |\n|---|" + "---|" * len(names))
    for g in names:
        print(f"| {g} | " + " | ".join(str(conf[g][p]) for p in names) + " |")
    print(f"\nОшибок записано: {len(errors)} (results/errors_{a.name}_{a.split}.json)")


if __name__ == "__main__":
    main()
