"""Общие функции: чтение разметки Label Studio, токенизация, нарезка на куски, метрики."""
import json
import re
from collections import defaultdict

LABELS = ["skill", "conditionals", "experience"]
# та же логика, что у разбиения на слова в GLiNER: слово (с дефисом) или одиночный символ
WORD_RE = re.compile(r"\w+(?:[-_]\w+)*|\S")
MAX_WORDS = 150          # длина куска в словах: GLiNER плохо работает с очень длинными текстами
BREAK = {".", ";", "!", "?", ":"}


def tokenize(text):
    """-> [(слово, начало_символа, конец_символа)]"""
    return [(m.group(), m.start(), m.end()) for m in WORD_RE.finditer(text)]


def _fix_utf16(text, start, end, expected):
    """Label Studio считает позиции в UTF-16: символ вне основной плоскости (эмодзи) занимает 2 позиции, а в Python 1.
    Пересчитывает позиции и возвращает (start, end), если фрагмент совпал с сохранённым текстом, иначе None."""
    if not any(ord(c) > 0xFFFF for c in text):
        return None
    at, pos = {0: 0}, 0
    for i, c in enumerate(text, 1):
        pos += 2 if ord(c) > 0xFFFF else 1
        at[pos] = i
    if start in at and end in at and text[at[start]:at[end]] == expected:
        return at[start], at[end]
    return None


def load_label_studio(path):
    """Читает экспорт Label Studio (JSON).
    -> (docs, report); doc = {id, name, text, entities: [(start, end, label)]}
    Неразмеченные и отменённые задачи пропускаются. Сущности, у которых
    text[start:end] не совпадает с сохранённым текстом, отбрасываются и считаются в report."""
    raw = json.load(open(path, encoding="utf-8"))
    docs = []
    report = {"tasks": len(raw), "skipped_tasks": 0, "bad_offsets": 0, "entities": 0, "fixed_offsets": 0, "bad_examples": []}
    for t in raw:
        anns = [a for a in t.get("annotations", []) if not a.get("was_cancelled")]
        if not anns:
            report["skipped_tasks"] += 1
            continue
        text = t["data"]["text"]
        ents = []
        for r in anns[0]["result"]:
            v = r["value"]
            start, end = v["start"], v["end"]
            if text[start:end] != v["text"]:
                fixed = _fix_utf16(text, start, end, v["text"])      # эмодзи в тексте: Label Studio считает в UTF-16
                if fixed is None:
                    report["bad_offsets"] += 1
                    report["bad_examples"].append((t["id"], v["text"][:50], text[start:end][:50]))
                    continue
                start, end = fixed
                report["fixed_offsets"] += 1
            ents.append((start, end, v["labels"][0]))
        report["entities"] += len(ents)
        docs.append({"id": t["id"], "name": t["data"].get("name", ""), "text": text, "entities": ents})
    return docs, report


def chunk_ranges(tokens, max_words=MAX_WORDS, lookback=40):
    """Режет список токенов на куски <= max_words, по возможности по концу предложения."""
    n, out, i = len(tokens), [], 0
    while i < n:
        j = min(i + max_words, n)
        if j < n:
            for k in range(j, max(i + max_words - lookback, i + 1), -1):
                if tokens[k - 1][0] in BREAK:
                    j = k
                    break
        out.append((i, j))
        i = j
    return out


def doc_to_chunks(doc):
    """Документ -> куски в формате обучения GLiNER:
    {"tokenized_text": [слова], "ner": [[первое_слово, последнее_слово (включительно), метка]]}
    Сущности, пересекающие границу куска, пропускаются."""
    tokens = tokenize(doc["text"])
    spans = []
    for s, e, label in doc["entities"]:
        idx = [i for i, t in enumerate(tokens) if t[2] > s and t[1] < e]
        if idx:
            spans.append((idx[0], idx[-1], label))
    chunks = []
    for i0, i1 in chunk_ranges(tokens):
        ner = [[a - i0, b - i0, l] for a, b, l in spans if a >= i0 and b < i1]
        chunks.append({"tokenized_text": [t[0] for t in tokens[i0:i1]], "ner": ner})
    return chunks


# ---------- метрики ----------
def _prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3), "tp": tp, "fp": fp, "fn": fn}


def _count_matches(gold, pred, lenient):
    """Сколько предсказаний совпало с эталоном (каждый эталон учитывается не более одного раза)."""
    if not lenient:
        return len(set(gold) & set(pred))
    used, tp = set(), 0
    for ps, pe, pl in pred:
        for gi, (gs, ge, gl) in enumerate(gold):
            if gi not in used and gl == pl and ps < ge and gs < pe:  # пересечение хотя бы в 1 символ
                used.add(gi)
                tp += 1
                break
    return tp


def score(golds, preds, labels=LABELS):
    """golds, preds: {doc_id: [(start, end, label)]}.
    -> {"strict": {label|all: prf}, "lenient": {...}}
    strict: границы и класс совпали точно; lenient: тот же класс и фрагменты пересекаются."""
    out = {}
    for mode in ("strict", "lenient"):
        tot = defaultdict(int)
        res = {}
        for lab in labels:
            tp = fp = fn = 0
            for d in golds:
                g = [x for x in golds[d] if x[2] == lab]
                p = [x for x in preds.get(d, []) if x[2] == lab]
                m = _count_matches(g, p, mode == "lenient")
                tp += m
                fp += len(p) - m
                fn += len(g) - m
            res[lab] = _prf(tp, fp, fn)
            tot["tp"] += tp
            tot["fp"] += fp
            tot["fn"] += fn
        res["all"] = _prf(tot["tp"], tot["fp"], tot["fn"])          # micro: все сущности в одну кучу
        res["macro"] = {k: round(sum(res[l][k] for l in labels) / len(labels), 3)   # macro: среднее по классам
                        for k in ("precision", "recall", "f1")}
        out[mode] = res
    return out
