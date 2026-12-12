"""Прогоняет модель по всем вакансиям ОДИН раз и сохраняет результат в SQLite (data/vacancies.db).
Сайт потом ищет по базе, а не гоняет модель на каждый запрос.

  MODEL_PATH=models/ft100 python -m backend.build_db --input data/db_final.json

Формат входа: список объектов с полями text (или data.text, или description) и, если есть, id, source, name,
company, url. Точные дубликаты пропускаются. Это самый долгий шаг на компьютере без видеокарты
(несколько секунд на вакансию), поэтому его удобнее выполнить в Colab и скачать data/vacancies.db.
"""
import argparse
import json
import os
import sqlite3
from collections import Counter

from backend import db
from backend.postprocess import condition_tags
from backend.predict import predict


def load_vacancies(path):
    for t in json.load(open(path, encoding="utf-8")):
        data = t.get("data", t)
        text = data.get("text") or data.get("description")
        if text:
            yield {"ext_id": str(data.get("id", t.get("id", ""))), "source": data.get("source", ""),
                   "name": data.get("name", ""), "company": data.get("company", ""), "url": data.get("url", ""),
                   "text": text}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", nargs="+", required=True)
    ap.add_argument("--db", default=db.DB_PATH)
    a = ap.parse_args()

    if os.path.exists(a.db):
        os.remove(a.db)
    con = sqlite3.connect(a.db)
    con.executescript(db.SCHEMA)
    seen, n = set(), 0
    for path in a.input:
        for v in load_vacancies(path):
            text = v["text"]
            if text in seen:                       # точные дубликаты не нужны
                continue
            seen.add(text)
            res = predict(text)
            cur = con.execute("INSERT INTO vacancies(ext_id, source, name, company, url, text, min_experience_years) "
                              "VALUES (?,?,?,?,?,?,?)",
                              (v["ext_id"], v["source"], v["name"], v["company"], v["url"], text,
                               res["min_experience_years"]))
            for e in res["entities"]:
                tags = ("," + ",".join(condition_tags(e["text"])) + ",") if e["type"] == "conditionals" else None
                con.execute("INSERT INTO entities(vacancy_id, type, text, norm, tags, start, end) VALUES (?,?,?,?,?,?,?)",
                            (cur.lastrowid, e["type"], e["text"], e["norm"], tags, e["start"], e["end"]))
            n += 1
            if n % 25 == 0:
                print("обработано", n)
    con.commit()
    print("Готово, вакансий:", n)
    from backend.skills_taxonomy import GROUP_OF
    top = Counter(r[0] for r in con.execute("SELECT norm FROM entities WHERE type='skill'"))
    new = [(k, c) for k, c in top.most_common() if k not in GROUP_OF and c >= 3]
    print("Навыки, которых нет в группах (backend/skills_taxonomy.py); добавьте нужные или SYNONYMS в postprocess.py:")
    print(new[:60])


if __name__ == "__main__":
    main()
