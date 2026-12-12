"""Согласованность двух разметчиков (раздел «Взаимная проверка с командой» в dataset card).
Оба разметили одни и те же вакансии в Label Studio и выгрузили JSON:
  python -m nlp.agreement --a data/annotator_a.json --b data/annotator_b.json
Вакансии сопоставляются по тексту (id в разных проектах разные)."""
import argparse

from .common import LABELS, load_label_studio, score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    a = ap.parse_args()
    A = {d["text"]: d["entities"] for d in load_label_studio(a.a)[0]}
    B = {d["text"]: d["entities"] for d in load_label_studio(a.b)[0]}
    common = [t for t in A if t in B]
    golds = {i: A[t] for i, t in enumerate(common)}
    preds = {i: B[t] for i, t in enumerate(common)}
    res = score(golds, preds)
    s = res["strict"]["all"]
    print(f"Общих вакансий: {len(common)}; сущностей у A: {sum(map(len, golds.values()))}, у B: {sum(map(len, preds.values()))}")
    print(f"Совпало точно: {s['tp']}; расхождений: {s['fp'] + s['fn']} (только у B: {s['fp']}, только у A: {s['fn']})")
    for mode in ("strict", "lenient"):
        print(f"согласованность, F1 ({mode}):", {k: v["f1"] for k, v in res[mode].items()})
    print("Класс с самым низким согласием:", min(LABELS, key=lambda l: res["strict"][l]["f1"]),
          "→ уточните правила разметки для него и разберите 3 спорных случая.")


if __name__ == "__main__":
    main()
