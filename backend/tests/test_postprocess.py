"""pytest backend/tests -q   (без модели и без FastAPI)"""
from backend.postprocess import (condition_tags, experience_context_ok, extract_years, min_years, normalize_skill,
                                 trim_conditional, trim_hyphen_skill)

YEARS = {
    "Опыт работы от 3 лет в DS": 3, "опыт работы в DS (DL) направлении от 1.5 года": 1.5,
    "Опыт работы в Data Science от 3х лет": 3, "от 2-ух лет": 2, "более 4 (четырех) лет опыта": 4,
    "1–3 года": 1, "от 3 до 5 лет": 3, "не менее 2 лет": 2, "без опыта": 0, "опыт не требуется": 0,
    "опыт от полугода": 0.5, "опыт работы в роли Data Scientist": None,
}


def test_years():
    for text, want in YEARS.items():
        assert extract_years(text) == want, text


def test_trim_hyphen():
    assert trim_hyphen_skill("ML-сервисов") == 2
    assert trim_hyphen_skill("Hadoop-кластер") == 6
    assert trim_hyphen_skill("scikit-learn") == len("scikit-learn")
    assert trim_hyphen_skill("Spark ML-моделей") == len("Spark ML")


def test_normalize():
    assert normalize_skill("с++") == "c++"          # первая буква русская
    assert normalize_skill("к8s") == "kubernetes"
    assert normalize_skill(" Питон. ") == "python"
    assert normalize_skill("ООП") == "ооп"           # настоящее русское сокращение не трогаем


def test_tags():
    assert condition_tags("Удалёнка, ДМС со стоматологией") == ["dms", "remote"]
    assert condition_tags("Ипотечные программы, скидки партнёров, спортзал") == ["discount", "mortgage", "sport"]
    assert condition_tags("Обучение за счёт компании, реферальная программа") == []      # исключены из правил


def test_experience_context():
    t = "Направление существует больше 5 лет, а у вас должен быть опыт работы в DS от 3 лет."
    a = t.index("больше 5 лет"); b = t.index("от 3 лет")
    assert not experience_context_ok(t, a, a + len("больше 5 лет"))
    assert experience_context_ok(t, b, b + len("от 3 лет"))
    assert experience_context_ok("Нужно 2+ года опыта", 6, 19)       # «опыт» внутри фрагмента


def test_trim_conditional():
    t = "Обучение за счет Компании: онлайн курсы в школе"
    assert t[:trim_conditional(t)] == "Обучение за счет Компании"
    assert trim_conditional("ДМС") == 3


def test_min_years_default():
    mk = lambda txt: {"type": "experience", "text": txt}
    assert min_years([mk("от 3 лет"), mk("опыт работы аналитиком")]) == 3
    assert min_years([mk("опыт работы аналитиком")]) == 1           # роль без срока -> от 1 года
    assert min_years([mk("без опыта")]) == 0
    assert min_years([{"type": "skill", "text": "SQL"}]) is None   # про опыт ничего нет -> «не указан»


def test_ab_synonyms():
    assert normalize_skill("А/Б тестов") == "a/b testing"
    assert normalize_skill("A/B-тестов") == "a/b testing"


def test_ab_and_ai():
    for t in ["A/B тестов", "А/Б тестирования", "A/B-тестов", "A/B тестирование"]:
        assert normalize_skill(t) == "a/b testing", t
    assert normalize_skill("ИИ") == "ai"


def test_min_years():
    E = lambda t: {"type": "experience", "text": t}
    assert min_years([]) is None
    assert min_years([{"type": "skill", "text": "Python"}]) is None
    assert min_years([E("опыт работы в финтехе")]) == 1               # без срока -> «от 1 года»
    assert min_years([E("от 3 лет"), E("опыт работы в роли DS")]) == 3
    assert min_years([E("без опыта")]) == 0


def test_experience_context_after():
    for t, span in [("Нужно не менее 3-х лет опыта работы в области DS", "не менее 3-х лет"),
                    ("Требования: не менее 3 лет работы в качестве Data Engineer", "не менее 3 лет"),
                    ("Стаж от 2 лет", "от 2 лет")]:
        a = t.index(span)
        assert experience_context_ok(t, a, a + len(span)), t
    far = "Наш отдел искусственного интеллекта и анализа данных существует больше 5 лет, " + "а " * 70 + "работает в офисе."
    a = far.index("больше 5 лет")
    assert not experience_context_ok(far, a, a + len("больше 5 лет"))
