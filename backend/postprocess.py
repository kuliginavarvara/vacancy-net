"""Постобработка: нормализация навыков, годы опыта, теги условий. Без нейросетей, чисто правила."""
import re

# Разные написания одного навыка -> один ключ. Расширяйте по списку частых навыков, который печатает build_db.
SYNONYMS = {
    "питон": "python", "пайтон": "python", "python3": "python", "python 3": "python",
    "sklearn": "scikit-learn", "scikit learn": "scikit-learn", "torch": "pytorch", "tensor flow": "tensorflow",
    "jupyter notebook": "jupyter", "jupyterlab": "jupyter", "hugging face": "huggingface",
    "machine learning": "ml", "машинное обучение": "ml", "dl": "deep learning", "глубокое обучение": "deep learning",
    "cv": "computer vision", "ии": "ai", "искусственный интеллект": "ai", "transformer": "transformers",
    "rl": "reinforcement learning", "timeseries": "time series", "time-series": "time series",
    "state-of-the-art": "sota", "state of the art": "sota", "data driven": "data-driven",
    "postgres": "postgresql", "постгрес": "postgresql", "mssql": "ms sql", "ms sql server": "ms sql",
    "sql server": "ms sql", "t-sql": "ms sql", "powerbi": "power bi", "power-bi": "power bi", "пауэр би": "power bi",
    "apache spark": "spark", "apache airflow": "airflow", "apache kafka": "kafka", "bigdata": "big data",
    "big-data": "big data", "map-reduce": "mapreduce", "k8s": "kubernetes", "кубернетес": "kubernetes",
    "ml flow": "mlflow", "ml-flow": "mlflow", "gitlab ci": "gitlab", "jupyrerhub": "jupyterhub",
    "apache superset": "superset", "golang": "go", "гит": "git", "докер": "docker", "red hat": "redhat",
    "neuralnet": "neural networks", "neural network": "neural networks", "нейросети": "neural networks",
    "нейронные сети": "neural networks", "finetuning": "fine-tuning", "fine tuning": "fine-tuning",
}


_CYR_LOOKALIKE = set("асеорхку")                       # русские буквы, похожие на латинские
_TO_LATIN = str.maketrans("асеорхку", "aceopxky")


def normalize_skill(text):
    """'  Питон. ' -> 'python'; 'с++' (русская «с») -> 'c++'."""
    t = re.sub(r"\s+", " ", text.strip().strip(".,;:()[]«»\"'").lower())
    if re.match(r"[аa]\s*[/-]?\s*[бb](?=[\s-]|$)", t):          # A/B, А/Б, AB, АБ: «A/B тестов», «а/б тестирования»
        return "a/b testing"
    cyr = set(re.findall(r"[а-яё]", t))
    if cyr and cyr <= _CYR_LOOKALIKE and re.search(r"[a-z0-9+#]", t):
        t = t.translate(_TO_LATIN)
    return SYNONYMS.get(t, t)


_HEAD = re.compile(r"^([A-Za-z0-9+#.]+(?: [A-Za-z0-9+#.]+)*)-(?=[а-яё])", re.I)


def trim_hyphen_skill(span_text):
    """Длина части, которую оставляем: 'ML-сервисов' -> 3 ('ML'), 'scikit-learn' -> целиком.
    Модель работает со словами целиком, а разметка может резать слово по дефису."""
    m = _HEAD.match(span_text)
    return len(m.group(1)) if m else len(span_text)


_WORD_NUM = {"одного": 1, "года": 1, "двух": 2, "трех": 3, "трёх": 3, "четырех": 4, "четырёх": 4,
             "пяти": 5, "шести": 6, "семи": 7, "десяти": 10}
_Y = r"(?:лет|года|год)\b"
_N = r"(\d+(?:[.,]\d+)?)"
_ZERO = re.compile(r"\bбез\s+опыта|опыт\w*\s+не\s+(?:требу\w+|нужен|обязател\w+)|не\s+требу\w+\s+опыт")
_YEAR_PATTERNS = [
    re.compile(_N + r"\s*(?:[-–—]|до)\s*\d+(?:[.,]\d+)?\s*\+?\s*" + _Y),   # 3-5 лет, от 3 до 5 лет -> 3
    re.compile(_N + r"\s*\([а-яё\s]+\)\s*" + _Y),                           # 4 (четырех) лет
    re.compile(_N + r"(?:\s*-?\s*[а-яё]{1,2})?\s*\+?\s*" + _Y),              # 3 года, 3+ года, 3-х лет, 3х лет, 1.5 года
]
_MONTHS = re.compile(_N + r"\s*мес")
_YEAR_WORDS = re.compile(r"(?:от|более|свыше|минимум|не менее)\s+(" + "|".join(_WORD_NUM) + r")\s*(?:лет|года|год)?\b")


def _num(x):
    v = float(x.replace(",", "."))
    return int(v) if v == int(v) else v


def extract_years(text):
    """'опыт работы от 3 лет в DS' -> 3; 'от 1.5 года' -> 1.5; 'без опыта' -> 0; 'опыт работы в DS' -> None."""
    t = text.lower()
    if _ZERO.search(t):
        return 0
    for p in _YEAR_PATTERNS:
        m = p.search(t)
        if m:
            return _num(m.group(1))
    m = _MONTHS.search(t)
    if m:
        return round(_num(m.group(1)) / 12, 2)
    if re.search(r"пол(?:у)?года", t):          # «полгода», «полугода»
        return 0.5
    m = _YEAR_WORDS.search(t)
    return _WORD_NUM[m.group(1)] if m else None


def trim_conditional(span_text):
    """Длина части, которую оставляем: «Обучение за счет Компании: онлайн курсы…» -> «Обучение за счет Компании».
    По правилу разметки после двоеточия идёт перечисление подробностей, оно не размечается."""
    i = span_text.find(":")
    return len(span_text[:i].rstrip()) if i > 0 else len(span_text)


def experience_context_ok(text, start, end):
    """Срок засчитывается, только если «опыт» или «стаж» есть в 120 символах до фрагмента или в нём самом,
    либо сразу после срока идёт «опыта», «стажа» или «работы» («не менее 3 лет опыта», «3 лет работы в качестве»).
    Так «существует больше 5 лет» (о компании) не становится требованием к кандидату.
    Знаки препинания не нужны: проверка идёт по символам, а не по предложениям."""
    return (bool(re.search(r"опыт|стаж", text[max(0, start - 120):end], re.I))
            or bool(re.match(r"\s*(?:опыт|стаж|работ)", text[end:end + 12], re.I)))


def min_years(entities):
    """Требование к опыту в годах.
    есть срок в тексте -> самое строгое значение; фразы об опыте есть (роль, сфера), а срока нет -> 1
    (правило проекта «опыт от 1 года»); об опыте в вакансии вообще ничего нет -> None («не указан»)."""
    exp = [e for e in entities if e["type"] == "experience"]
    ys = [extract_years(e["text"]) for e in exp]
    ys = [y for y in ys if y is not None]
    if ys:
        return max(ys)
    return 1 if exp else None


COND_RULES = {   # шесть категорий условий (правила разметки)
    "mortgage": r"ипотек|ипотечн|кредит|займ",
    "benefits": r"льгот",
    "discount": r"скидк",
    "dms": r"\bдмс\b|страхов|медицинск",
    "remote": r"удал[её]н|remote|дистанц",
    "sport": r"спортзал|спортивн\w+ зал|тренажёрн|тренажерн|фитнес|спорт",
}


def condition_tags(text):
    t = text.lower()
    return sorted(tag for tag, rx in COND_RULES.items() if re.search(rx, t))
