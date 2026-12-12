"""Проверка predict.extract_spans на «поддельной» модели: без GLiNER и без интернета."""
from backend import predict as P


class FakeModel:
    """Возвращает заранее заданные фрагменты и запоминает, с какими названиями классов её вызвали."""
    def __init__(self, found):
        self.found, self.labels = found, None

    def predict_entities(self, text, labels, threshold=0.5):
        self.labels = list(labels)
        return [{"start": text.index(t), "end": text.index(t) + len(t), "label": l, "score": s, "text": t}
                for t, l, s in self.found if t in text]


TEXT = "Нужен аналитик. Опыт работы в DS от 3 лет, знание Hadoop-кластеров и SQL. Удалёнка: гибкий график. О компании: мы развиваем платформу данных, проводим внутренние семинары и митапы, поддерживаем открытый код. Отдел существует больше 5 лет."


def test_postprocess_inside_extract_spans():
    m = FakeModel([("Hadoop-кластеров", "skill", .8), ("SQL", "skill", .9), ("от 3 лет", "experience", .9),
                   ("больше 5 лет", "experience", .6), ("Удалёнка: гибкий график", "conditionals", .9)])
    out = {(e["label"], e["text"]) for e in P.extract_spans(m, TEXT)}
    assert ("skill", "Hadoop") in out                       # обрезка по дефису
    assert ("conditionals", "Удалёнка") in out              # обрезка условия до двоеточия
    assert ("experience", "от 3 лет") in out
    assert ("experience", "больше 5 лет") not in out        # «опыт» далеко: срок про компанию


def test_prompts_are_mapped_back():
    prompts = {"skill": "инструмент", "conditionals": "льгота", "experience": "опыт"}
    m = FakeModel([("SQL", "инструмент", .9)])
    out = P.extract_spans(m, TEXT, prompts=prompts)
    assert m.labels == ["инструмент", "льгота", "опыт"] and out[0]["label"] == "skill"


def test_predict_result_shape(monkeypatch):
    monkeypatch.setattr(P, "get_model", lambda: FakeModel([("SQL", "skill", .9), ("от 3 лет", "experience", .9)]))
    r = P.predict(TEXT)
    assert r["min_experience_years"] == 3 and r["entities"][0]["norm"] in ("sql", None)
