"""Веб-сервис: POST /extract (контракт API v1.0) + поиск по вакансиям + отдача страницы из frontend/.
Запуск из КОРНЯ проекта:  uvicorn backend.main:app --reload     Swagger: http://127.0.0.1:8000/docs
Режим заглушки без модели:  USE_STUB=1 uvicorn backend.main:app
"""
import os
import re
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend import predict as nlp
from . import db

MAX_TEXT_LEN = 10000
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="Vacancy NET", version="1.0",
              description="Извлечение навыков, условий и требований к опыту из вакансий ML/DS.")
# CORS нужен, только если страницу открывать с другого адреса (например, python -m http.server 3000).
# Для публичного сервиса список адресов лучше ограничить: CORS_ORIGINS="https://my-site.com"
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])


class ApiError(Exception):
    def __init__(self, code: str, message: str, status: int):
        self.code, self.message, self.status = code, message, status


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, e: ApiError):
    return JSONResponse({"error": e.code, "message": e.message}, status_code=e.status)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, e: RequestValidationError):
    return JSONResponse({"error": "invalid_request", "message": "Ожидается JSON вида {\"text\": \"...\"}."},
                        status_code=400)


class ExtractRequest(BaseModel):
    text: str


class Entity(BaseModel):
    text: str
    type: str                       # skill | conditionals | experience
    start: int
    end: int
    score: float
    norm: Optional[str] = None      # нормализованное название навыка


class ExtractResponse(BaseModel):
    entities: List[Entity]
    min_experience_years: Optional[float] = None   # None: лет в тексте нет


@app.post("/extract", response_model=ExtractResponse, tags=["NLP"])
def extract(req: ExtractRequest):
    letters = re.findall(r"[^\W\d_]", req.text)
    if not letters:
        raise ApiError("empty_text", "Введите текст вакансии.", 400)
    if len(req.text) > MAX_TEXT_LEN:
        raise ApiError("text_too_long", f"Текст длиннее {MAX_TEXT_LEN} символов.", 400)
    if sum("а" <= c.lower() <= "я" or c.lower() == "ё" for c in letters) / len(letters) < 0.1:
        raise ApiError("unsupported_language", "Поддерживаются вакансии на русском языке.", 400)
    try:
        return nlp.predict(req.text)            # смещения start/end относятся к исходному тексту
    except nlp.ModelUnavailable:
        raise ApiError("model_unavailable", "Модель временно недоступна, попробуйте позже.", 503)


def _con():
    try:
        return db.connect()
    except FileNotFoundError:
        raise ApiError("db_unavailable", "База вакансий не найдена (выполните python -m backend.build_db).", 503)


@app.get("/api/skills", tags=["Поиск"])
def skills():
    """Каталог для боксов: навыки по группам с числом вакансий, «Другое», условия."""
    return db.skills_catalog(_con())


@app.get("/api/vacancies", tags=["Поиск"])
def vacancies(skill: List[str] = Query(default=[]), condition: List[str] = Query(default=[]),
              max_exp: Optional[float] = None, limit: int = 30, offset: int = 0):
    """Подбор вакансий: все выбранные условия обязательны, опыт не выше max_exp,
    навыки: сначала вакансии с наибольшим числом совпавших."""
    return db.search_vacancies(_con(), skill, condition, max_exp, min(limit, 50), offset)


@app.get("/health", tags=["Служебное"])
def health():
    return {"status": "ok"}


# Страница сайта: всё из папки frontend/ (index.html, app.js, style.css) отдаётся с корня.
# Монтируется ПОСЛЕДНИМ, чтобы не перекрывать маршруты API (/extract, /docs, /api/...).
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
