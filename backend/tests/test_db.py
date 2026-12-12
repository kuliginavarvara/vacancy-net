"""pytest backend/tests -q   (без модели и без FastAPI): каталог навыков и поиск с сортировкой по совпадению."""
import sqlite3

from backend import db
from backend.skills_taxonomy import LABELS


def make_db():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript(db.SCHEMA)
    data = [  # (название, навыки, теги условий, опыт)
        ("DS A", ["python", "pandas", "sql", "ml", "spark"], ["remote", "dms"], 3),
        ("DS B", ["python", "sql"], ["dms"], None),
        ("DE C", ["python", "spark", "airflow", "kafka"], ["remote"], 1),
        ("BI D", ["power bi", "excel", "my-custom-tool"], [], 0),
    ]
    for i, (name, skills, tags, exp) in enumerate(data, 1):
        con.execute("INSERT INTO vacancies(id, ext_id, source, name, company, url, text, min_experience_years) "
                    "VALUES (?,?,?,?,?,?,?,?)", (i, f"x{i}", "hh.ru", name, "Компания", "", "текст " + name, exp))
        pos = 0
        for k in skills:
            con.execute("INSERT INTO entities(vacancy_id, type, text, norm, tags, start, end) VALUES (?,?,?,?,?,?,?)",
                        (i, "skill", LABELS.get(k, "My-Custom-Tool"), k, None, pos, pos + 1))
            pos += 2
        for t in tags:
            con.execute("INSERT INTO entities(vacancy_id, type, text, norm, tags, start, end) VALUES (?,?,?,?,?,?,?)",
                        (i, "conditionals", t, None, f",{t},", pos, pos + 1))
    con.commit()
    return con


def test_catalog_groups_and_other():
    c = db.skills_catalog(make_db())
    groups = {g["id"]: g for g in c["groups"]}
    assert groups["python"]["parent"] == {"key": "python", "label": "Python", "count": 3}
    assert groups["python"]["items"][0]["key"] == "pandas"                      # группа не пустая
    assert [i["key"] for i in groups["bigdata"]["items"]][:2] == ["spark", "airflow"]   # по убыванию частоты
    assert "dev" not in groups                                                  # пустые группы скрыты
    assert [o["label"] for o in c["other"]] == ["My-Custom-Tool"]              # неизвестный навык: «Другое»
    assert {x["tag"]: x["count"] for x in c["conditions"]}["remote"] == 2
    assert c["vacancies"] == 4


def test_ranking_by_matches():
    r = db.search_vacancies(make_db(), skills=["python", "sql", "pandas"])
    names = [i["name"] for i in r["items"]]
    assert names == ["DS A", "DS B", "DE C"]                                   # 3, 2, 1 совпадение; BI D без совпадений скрыта
    assert r["items"][0]["matched"] == 3 and r["items"][0]["total_skills"] == 5
    assert r["items"][0]["skills"][0]["matched"] is True                        # совпавшие навыки идут первыми


def test_conditions_and_experience():
    con = make_db()
    assert [i["name"] for i in db.search_vacancies(con, conditions=["remote", "dms"])["items"]] == ["DS A"]   # условия: все сразу
    r = db.search_vacancies(con, max_exp=1)
    assert [i["name"] for i in r["items"]] == ["DS B", "DE C", "BI D"]         # нет требований подходит всем; 3 года не подходит
    assert [i["name"] for i in db.search_vacancies(con, max_exp=0)["items"]] == ["DS B", "BI D"]


def test_no_skills_returns_all_in_order():
    r = db.search_vacancies(make_db(), limit=2)
    assert r["total"] == 4 and [i["name"] for i in r["items"]] == ["DS A", "DS B"]
