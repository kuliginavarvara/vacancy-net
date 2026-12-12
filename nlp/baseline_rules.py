"""Простое базовое решение без нейросети: словарь навыков из train + регулярные выражения.
Нужно для сравнения «базовое решение / готовая модель без дообучения / наша модель» (карточка 08).
Словарь строится ТОЛЬКО из обучающей части, поэтому утечки из dev/test нет."""
import re

EXP_RE = re.compile(r"(?i)\bопыт\w*\s+работ\w*[^.;:\n,]{0,60}")          # «опыт работы ...» до знака препинания
COND_RE = re.compile(r"(?i)\b(?:дмс|медицинск\w+ страхован\w+|страхован\w+|удал[её]нн\w+|гибрид\w*|"
                     r"скидк\w+|спортзал\w*|обучени\w+|тк рф)")


def make_predictor(train_docs):
    skills = {d["text"][s:e].strip().lower() for d in train_docs for s, e, l in d["entities"] if l == "skill"}
    skills = sorted((x for x in skills if len(x) >= 2), key=len, reverse=True)
    skill_re = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(x) for x in skills) + r")(?!\w)", re.I)

    def predict(text):
        out = [(m.start(), m.end(), "skill") for m in skill_re.finditer(text)]
        out += [(m.start(), m.start() + len(m.group().rstrip()), "experience") for m in EXP_RE.finditer(text)]
        out += [(m.start(), m.end(), "conditionals") for m in COND_RE.finditer(text)]
        return out

    return predict
