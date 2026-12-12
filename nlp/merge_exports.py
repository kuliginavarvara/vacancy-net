"""Склеивает экспорты Label Studio (по одному на агрегатор) в один файл для обучения.

  python -m nlp.merge_exports data/p1.json data/p2.json --out data/labelstudio_all.json

id задач сохраняются; если id двух файлов совпали, второй файл сдвигается. Вакансии с одинаковым текстом
берутся один раз. В data добавляется поле source (откуда вакансия), если его там не было."""
import argparse
import json
import os


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out, used, texts, dup, shifted = [], set(), set(), 0, 0
    for f in a.files:
        raw = json.load(open(f, encoding="utf-8"))
        offset = max(used) if {t["id"] for t in raw} & used else 0
        shifted += bool(offset)
        added = set()
        for t in raw:
            if t["data"]["text"] in texts:
                dup += 1
                continue
            texts.add(t["data"]["text"])
            t["id"] += offset
            t["data"].setdefault("source", os.path.basename(f))
            out.append(t)
            added.add(t["id"])
        used |= added
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Вакансий в итоговом файле: {len(out)} (дубликатов пропущено: {dup}; файлов со сдвигом id: {shifted}) → {a.out}")


if __name__ == "__main__":
    main()
