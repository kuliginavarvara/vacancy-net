# Vacancy NER: извлечение требований из вакансий аналитиков

Сервис находит в тексте вакансии сущности трёх типов: `skill` (инструменты), `conditionals` (условия работы)
и `experience` (требования к опыту). Модель: GLiNER, дообученный на вакансиях, размеченных вручную.
Сайт ищет вакансии по выбранным навыкам и условиям и подсвечивает найденное в тексте.

## Структура

| Папка | Что там |
|---|---|
| `data/` | разметка из Label Studio (два экспорта и склеенный `labelstudio_all.json`), разбиение `splits.json` |
| `nlp/` | данные, обучение и оценка модели (запускается вручную): `prepare_data.py`, `train.py`, `evaluate.py`, `common.py` |
| `backend/` | сервис: `main.py` (FastAPI), `predict.py`, `postprocess.py`, `db.py`, `build_db.py`, `tests/` |
| `frontend/` | страница сайта: `index.html`, `app.js`, `style.css` |
| `results/` | `experiments.csv` (журнал экспериментов), списки ошибок |
| `REPORT.md` | командная часть отчёта |

Все команды запускаются **из корня проекта** (где лежит этот README).

## Запуск с нуля

```bash
git clone <ссылка на репозиторий> && cd vacancy-ner
conda create -n vacancy-ner python=3.11 -y && conda activate vacancy-ner    # или python -m venv .venv
pip install -r requirements.txt
```

### 1. Данные
Экспорты Label Studio (по одному на агрегатор) положите в `data/` и склейте в один файл, затем разделите:
```bash
python -m nlp.merge_exports data/project-1-fixed.json data/project-2.json --out data/labelstudio_all.json
python -m nlp.prepare_data --data data/labelstudio_all.json
```
Создаётся `data/splits.json`. Вакансии делятся целиком, почти-дубликаты попадают в одну часть,
а уже распределённые вакансии не двигаются при добавлении новой разметки (тест остаётся тем же).

### 2. Базовые решения (для сравнения)
```bash
python -m nlp.evaluate --model rules --name rules --split dev                              # простое: словарь из train + регулярки
python -m nlp.evaluate --model urchade/gliner_multi-v2.1 --name zero_shot --split dev      # готовая модель без дообучения
```
В model card сравниваются три строки: простое базовое решение, готовая модель без дообучения, наша модель.
Готовой модели названия классов «skill» и «conditionals» мало что говорят, поэтому проверьте её честнее: с более низким порогом
(`--threshold 0.1`, `0.2`, `0.3`) и с описательными названиями классов:
```bash
python -m nlp.evaluate --model urchade/gliner_multi-v2.1 --name zero_shot_prompts --split dev --threshold 0.3 \
  --prompts "skill=программа, библиотека или технология;conditionals=льгота или условие работы;experience=требуемый опыт работы"
```

### 3. Обучение (в Colab с GPU около 7 минут; на Mac без видеокарты Nvidia около 35 минут, только на CPU)
**Colab:** colab.research.google.com → новый блокнот → Среда выполнения → Сменить тип среды → T4 GPU. В ячейках:
```python
!pip install -q gliner
from google.colab import drive; drive.mount('/content/drive')      # сюда сохраняем модели, чтобы не потерять
# загрузите архив проекта через панель файлов слева, затем:
!unzip -q vacancy-ner-v3.zip
%cd vacancy-ner-v3
# положите два файла разметки в папку data/ (перетащите в панель файлов), затем команды из шагов 1–2
```
Основная модель (100 % обучающих данных) и проверка на dev:
```bash
python -m nlp.train --out /content/drive/MyDrive/vacancy-ner/ft100 --epochs 10
python -m nlp.evaluate --model /content/drive/MyDrive/vacancy-ner/ft100 --name ft100 --split dev --frac 1.0
```
Кривая обучения (доля данных, карточка 06): повторите обучение с `--frac 0.25` и `--frac 0.5` (разные `--out` и `--name`).
Порог: `evaluate ... --threshold 0.3` и `0.7` (без нового обучения). Всё подбирается только по **dev**.
Когда лучшая модель выбрана, **один раз** запустите на test три варианта: `--model rules`, `--model urchade/gliner_multi-v2.1` и свою
(`--split test`, имена с суффиксом `_FINAL`). Перед закрытием Colab скопируйте `results/` на Диск: `!cp -r results /content/drive/MyDrive/vacancy-ner/`.

**Главная метрика**: span-level macro-F1 (границы и класс совпали точно, среднее по трём классам).
Дополнительно: мягкая версия (достаточно пересечения), F1/precision/recall по классам.
Все запуски пишутся в `results/experiments.csv`, ошибки и матрица ошибок: `results/errors_<name>_<split>.json` и `metrics_*.json`.
Версии библиотек, время и оборудование обучения: `<папка модели>/train_info.json` и `requirements_freeze.txt`.

**Без Colab (Mac):** `caffeinate -i python -m nlp.train --data data/labelstudio_all.json --out models/ft100 --epochs 10`
(по замеру около 33 минут для 113 вакансий; 25 % данных около 7 минут, 50 % около 15).
Весь набор экспериментов для карточки 06 (базовые решения, три обучения, пороги, финальный test) одной командой, с продолжением после обрыва:
`caffeinate -i bash run_experiments.sh 2>&1 | tee -a results/run.log` (около 1 часа 15 минут). Не используйте `--device mps`: на GLiNER он
примерно в 10 раз медленнее CPU (58 секунд на шаг вместо 5).

Если `nlp/train.py` падает на импортах `gliner.training`, интерфейс обучения в вашей версии GLiNER отличается:
пришлите текст ошибки и вывод `pip show gliner`.

### Скрипты для карточек
```bash
python -m nlp.agreement --a data/annotator_a.json --b data/annotator_b.json   # dataset card: взаимная проверка разметчиков
python -m nlp.stress_test                                                      # карточка 07: нестандартный ввод (через API)
python -m nlp.model_stats --model <папка модели>                               # model card: размер, память, время на текст
```

### 4. Модель для сервиса
Папка модели (`models/ft100` после обучения в Colab) весит сотни мегабайт и в git не кладётся (`models/` в `.gitignore`).
Скачайте её из Colab (`!zip -r ft100.zip models/ft100`, затем `files.download('ft100.zip')`, либо возьмите с Google Диска)
и распакуйте в `models/ft100`. Модель обучена на `gliner==0.2.16` и `transformers==4.46.3`, ставьте такие же версии.
Путь к модели задаёт переменная `MODEL_PATH` (по умолчанию `models/gliner-vacancies`). Ссылка на модель: ⟨вставьте ссылку на Диск или Hub⟩.

### 5. База вакансий для поиска
Модель один раз прогоняется по вакансиям сайта (`data/db_final.json`: поля id, source, name, company, url, text).
На GPU это быстро, поэтому удобно сделать в Colab и скачать `data/vacancies.db`; на компьютере без GPU это несколько минут.
```bash
MODEL_PATH=models/ft100 python -m backend.build_db --input data/db_final.json
```
В конце печатаются навыки, которых нет в группах (`backend/skills_taxonomy.py`): добавьте нужные.

### 6. Запуск сервиса
```bash
MODEL_PATH=models/ft100 uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Сайт: http://127.0.0.1:8000/ · Swagger: http://127.0.0.1:8000/docs

На сайте навыки сгруппированы (группы и подписи в `backend/skills_taxonomy.py`), вакансии сортируются по числу совпавших навыков,
условия и опыт работают как фильтры, а внизу страницы есть блок «Проверить модель на своём тексте».

Без модели (заглушка, ответ всегда один и тот же): `USE_STUB=1 uvicorn backend.main:app`.
Публичная ссылка на время показа: `ngrok http 8000` (на бесплатном тарифе ссылка меняется при каждом перезапуске).

Страницу можно открыть и отдельно от API: `cd frontend && python -m http.server 3000`, в `frontend/app.js`
указать `const API = "http://127.0.0.1:8000"`. Бэкенд при этом разрешает запросы с других адресов (CORS).

## Запуск на своём компьютере (VS Code, conda)
```bash
conda activate <окружение>
cd <папка проекта>                       # где лежат README.md, nlp, backend
pip install -r requirements.txt          # те же версии gliner и transformers, что в Colab
# положите модель в models/ft100, вакансии сайта в data/db_final.json (и, если сделали в Colab, data/vacancies.db)
python -m backend.build_db --input data/db_final.json            # только если базы ещё нет
MODEL_PATH=models/ft100 uvicorn backend.main:app --port 8000
pytest backend/tests -q
MODEL_PATH=models/ft100 python -m nlp.stress_test                # таблица нестандартного ввода (карточка 07)
python -m nlp.model_stats --model models/ft100                   # размер, память, время на текст (model card)
```

### 7. Тесты
```bash
pytest backend/tests -q        # test_postprocess.py идёт без модели и без FastAPI
```

## Контракт API v1.0

`POST /extract`, тело: `{"text": "Нужен аналитик, опыт работы от 3 лет, SQL, Python. Гибрид, ДМС."}`

Ответ 200:
```json
{"entities": [
   {"text": "опыт работы от 3 лет", "type": "experience", "start": 16, "end": 36, "score": 0.91, "norm": null},
   {"text": "SQL", "type": "skill", "start": 38, "end": 41, "score": 0.97, "norm": "sql"}],
 "min_experience_years": 3}
```
`start`/`end` это смещения в символах исходного текста. `min_experience_years`: срок из текста (самое строгое значение; возможны дробные, например 1.5), `0` для «без опыта», `1`, если опыт указан
фразой без срока («опыт работы в финтехе»), `null`, если требований к опыту нет.

Ошибки: `{"error": "код", "message": "текст для пользователя"}`

| Ситуация | error | HTTP |
|---|---|---|
| пустой текст или только знаки препинания | `empty_text` | 400 |
| длиннее 10 000 символов | `text_too_long` | 400 |
| текст не на русском | `unsupported_language` | 400 |
| неверный JSON или нет поля `text` | `invalid_request` | 400 |
| модель не загрузилась | `model_unavailable` | 503 |
| базы вакансий нет (только поиск) | `db_unavailable` | 503 |

## Безопасность
В репозитории нет ключей, токенов и паролей; настройки задаются переменными окружения
(`MODEL_PATH`, `DB_PATH`, `THRESHOLD`, `USE_STUB`, `CORS_ORIGINS`). Секреты, если появятся, хранить в `.env` (он в `.gitignore`).
Чего не хватает: авторизации и ограничения частоты запросов; по умолчанию CORS разрешает любые адреса
(для публичного сервиса задать `CORS_ORIGINS`).
