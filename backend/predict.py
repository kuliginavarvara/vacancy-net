"""Функция predict(text) -> dict. Именно её вызывает веб-сервис (см. контракт API v1.0)."""
import os

from nlp.common import LABELS, chunk_ranges, tokenize
from .postprocess import (experience_context_ok, min_years, normalize_skill, trim_conditional,
                          trim_hyphen_skill)

MODEL_PATH = os.getenv("MODEL_PATH", "models/gliner-vacancies")   # папка или id модели на HuggingFace
THRESHOLD = float(os.getenv("THRESHOLD", "0.5"))
_model = None

STUB = {  # ответ заглушки: сервис можно делать и тестировать до того, как модель обучена
    "entities": [
        {"text": "Python", "type": "skill", "start": 0, "end": 6, "score": 0.99, "norm": "python"},
        {"text": "опыт работы в DS", "type": "experience", "start": 8, "end": 24, "score": 0.9, "norm": None},
    ],
    "min_experience_years": None,
}


class ModelUnavailable(Exception):
    pass


def get_model():
    global _model
    if _model is None:
        try:
            from gliner import GLiNER
            _model = GLiNER.from_pretrained(MODEL_PATH)
            import torch
            if torch.cuda.is_available():
                _model.to("cuda")
        except Exception as e:  # нет папки с моделью, нет библиотеки, нет памяти...
            raise ModelUnavailable(str(e))
    return _model


def extract_spans(model, text, threshold=THRESHOLD, prompts=None):
    """Длинный текст режется на куски, предсказания сдвигаются в координаты исходного текста.
    prompts: необязательно, {наш класс: текст-подсказка для модели}; нужно только для проверки готовой модели без
    дообучения (zero-shot), которой названия «skill» и «conditionals» ничего не говорят."""
    names = prompts or {l: l for l in LABELS}
    back = {v: k for k, v in names.items()}
    tokens = tokenize(text)
    found = {}
    for i0, i1 in chunk_ranges(tokens):
        c0, c1 = tokens[i0][1], tokens[i1 - 1][2]
        for e in model.predict_entities(text[c0:c1], list(names.values()), threshold=threshold):
            label = back.get(e["label"], e["label"])
            st, en = e["start"] + c0, e["end"] + c0
            if label == "skill":
                en = st + trim_hyphen_skill(text[st:en])     # «ML-сервисов» -> «ML»
            if label == "conditionals":
                en = st + trim_conditional(text[st:en])       # «Обучение за счет Компании: курсы…» -> до двоеточия
            if label == "experience" and not experience_context_ok(text, st, en):
                continue                                      # «существует больше 5 лет» — не опыт кандидата
            key = (st, en, label)
            found[key] = max(found.get(key, 0.0), float(e["score"]))
    return [{"start": s, "end": e, "label": l, "score": sc, "text": text[s:e]}
            for (s, e, l), sc in sorted(found.items())]


def predict(text, threshold=THRESHOLD):
    if os.getenv("USE_STUB") == "1":
        return STUB
    ents = []
    for e in extract_spans(get_model(), text, threshold):
        ents.append({
            "text": e["text"], "type": e["label"], "start": e["start"], "end": e["end"],
            "score": round(e["score"], 3),
            "norm": normalize_skill(e["text"]) if e["label"] == "skill" else None,
        })
    return {"entities": ents, "min_experience_years": min_years(ents)}
