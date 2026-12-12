"""SQLite: вакансии и найденные в них сущности, каталог навыков по группам и поиск с сортировкой по совпадению.
Без FastAPI, поэтому легко тестируется."""
import os
import sqlite3
from collections import Counter, defaultdict

from .skills_taxonomy import COND_LABELS, CONDITIONS, GROUPS, GROUP_OF, LABELS

DB_PATH = os.getenv("DB_PATH", "data/vacancies.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS vacancies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ext_id TEXT,                            -- id из исходного файла (например, hh_1)
    source TEXT,                            -- агрегатор: hh.ru, habr
    name TEXT,
    company TEXT,
    url TEXT,
    text TEXT NOT NULL,
    min_experience_years REAL               -- NULL: требований к опыту нет; 1: опыт указан без срока
);
CREATE TABLE IF NOT EXISTS entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vacancy_id INTEGER NOT NULL REFERENCES vacancies(id),
    type TEXT NOT NULL,                     -- skill | conditionals | experience
    text TEXT NOT NULL,
    norm TEXT,                              -- ключ навыка (для skill)
    tags TEXT,                              -- ',remote,dms,' (для conditionals)
    start INTEGER NOT NULL,
    end INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ent_vac ON entities(vacancy_id);
CREATE INDEX IF NOT EXISTS idx_ent_norm ON entities(type, norm);
"""


def connect(path=None):
    path = path or DB_PATH
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con


def skills_catalog(con):
    """Каталог для боксов: навыки по группам с числом вакансий, плюс «Другое» и условия.
    {"groups": [{id, title, parent: {key, label, count}|None, items: [{key, label, count}]}],
     "other": [...], "conditions": [{tag, label, count}], "vacancies": N}"""
    counts = Counter()
    raw = defaultdict(Counter)
    for r in con.execute("SELECT norm, text, COUNT(*) c, COUNT(DISTINCT vacancy_id) n FROM entities "
                         "WHERE type='skill' AND norm IS NOT NULL GROUP BY norm, text"):
        raw[r["norm"]][r["text"]] += r["c"]
    for r in con.execute("SELECT norm, COUNT(DISTINCT vacancy_id) n FROM entities "
                         "WHERE type='skill' AND norm IS NOT NULL GROUP BY norm"):
        counts[r["norm"]] = r["n"]

    def item(key):
        label = LABELS.get(key) or raw[key].most_common(1)[0][0]       # неизвестный навык: самое частое написание
        return {"key": key, "label": label, "count": counts[key]}

    groups = []
    for g in GROUPS:
        par = g["parent"][0] if g["parent"] else None
        items = sorted((item(k) for k, _ in g["items"] if counts[k]), key=lambda x: -x["count"])
        parent = item(par) if par and counts[par] else None
        if items or parent:
            groups.append({"id": g["id"], "title": g["title"], "parent": parent, "items": items})
    other = sorted((item(k) for k in counts if k not in GROUP_OF), key=lambda x: (-x["count"], x["label"].lower()))
    tag_counts = Counter()
    for r in con.execute("SELECT tags, vacancy_id FROM entities WHERE type='conditionals' AND tags IS NOT NULL"):
        for t in set(filter(None, r["tags"].split(","))):
            tag_counts[(t, r["vacancy_id"])] += 1
    per_tag = Counter(t for (t, _v) in tag_counts)
    conditions = [{"tag": t, "label": l, "count": per_tag[t]} for t, l in CONDITIONS]
    total = con.execute("SELECT COUNT(*) FROM vacancies").fetchone()[0]
    return {"groups": groups, "other": other, "conditions": conditions, "vacancies": total}


def search_vacancies(con, skills=(), conditions=(), max_exp=None, limit=20, offset=0):
    """Подбор вакансий.
    Условия: нужны ВСЕ выбранные. Опыт: показываются вакансии, где требуется не больше max_exp лет
    (если требований к опыту нет, вакансия подходит всем).
    Навыки: вакансия подходит, если есть хотя бы один выбранный; сортировка по числу совпавших навыков,
    затем по доле совпавших среди навыков вакансии."""
    where, params = [], []
    for c in conditions:
        where.append("EXISTS (SELECT 1 FROM entities e WHERE e.vacancy_id=v.id AND e.type='conditionals' AND e.tags LIKE ?)")
        params.append(f"%,{c},%")
    if max_exp is not None:
        where.append("(v.min_experience_years IS NULL OR v.min_experience_years <= ?)")
        params.append(max_exp)
    cond = (" WHERE " + " AND ".join(where)) if where else ""
    vac = con.execute(f"SELECT * FROM vacancies v{cond} ORDER BY v.id", params).fetchall()
    ids = [v["id"] for v in vac]
    ents = defaultdict(list)
    for i in range(0, len(ids), 500):                     # IN (...) порциями, чтобы не упереться в лимит SQLite
        chunk = ids[i:i + 500]
        q = ",".join("?" * len(chunk))
        for e in con.execute(f"SELECT vacancy_id, type, text, norm, tags, start, end FROM entities "
                             f"WHERE vacancy_id IN ({q}) ORDER BY start", chunk):
            ents[e["vacancy_id"]].append(dict(e))
    chosen = set(skills)
    results = []
    for v in vac:
        e_list = ents[v["id"]]
        keys = list(dict.fromkeys(e["norm"] for e in e_list if e["type"] == "skill" and e["norm"]))
        matched = [k for k in keys if k in chosen]
        if chosen and not matched:
            continue
        results.append((len(matched), len(matched) / max(1, len(keys)), v, e_list, keys, set(matched)))
    results.sort(key=lambda r: (-r[0], -r[1], r[2]["id"]))
    total = len(results)
    first = {}
    for e in (x for r in results for x in r[3] if x["type"] == "skill" and x["norm"]):
        first.setdefault(e["norm"], e["text"])
    items = []
    for n_match, _ratio, v, e_list, keys, mset in results[offset:offset + limit]:
        skills_out = sorted(({"key": k, "label": LABELS.get(k) or first.get(k, k), "matched": k in mset} for k in keys),
                            key=lambda s: not s["matched"])
        tags = sorted({t for e in e_list if e["type"] == "conditionals" and e["tags"]
                       for t in e["tags"].split(",") if t})
        items.append({"id": v["id"], "ext_id": v["ext_id"], "source": v["source"], "name": v["name"],
                      "company": v["company"], "url": v["url"], "text": v["text"],
                      "min_experience_years": v["min_experience_years"],
                      "matched": n_match, "total_skills": len(keys), "skills": skills_out,
                      "conditions": [{"tag": t, "label": COND_LABELS[t]} for t in tags if t in COND_LABELS],
                      "entities": [{"type": e["type"], "text": e["text"], "start": e["start"], "end": e["end"]}
                                   for e in e_list]})
    return {"total": total, "items": items}
