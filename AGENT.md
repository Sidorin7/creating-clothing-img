Техническая документация для Codex: Telegram WebApp «AI Outfit Builder»
📌 1. Общая идея проекта

Пользователь:

Открывает Telegram-бота

Жмёт кнопку «Собрать образ из моей одежды»

Через WebApp или через обычное отправление фото загружает фотографии своих вещей

ИИ:

распознаёт тип одежды (брюки, куртка, обувь и т. д.)

делает векторизацию стиля/цветов

генерирует визуально реалистичные аутфиты

отправляет их пользователю в Telegram в виде изображений

📌 2. Архитектура
2.1 Компоненты
Компонент Описание
Telegram Bot Bot API + Webhook/Long Polling; принимает фото, вызывает WebApp
Telegram WebApp Web-интерфейс для загрузки и просмотра одежды
Backend API (FastAPI / Node.js) Принимает изображения, вызывает ИИ, хранит каталоги одежды
AI Service (OpenAI API / local model) Классифицирует одежду, создаёт embeddings, генерирует образы
Storage (S3 / GCS / Supabase Storage) Хранит изображения одежды и сгенерированные аутфиты
Database (PostgreSQL) Хранение пользователей, вещей, метаданных, истории образов
📌 3. Функциональные требования
3.1 Загрузка изображений

пользователь загружает 1–10 фотографий одежды

поддерживаем: JPG, PNG, HEIC

возможен WebApp drag&drop

3.2 Обработка изображений

ИИ должен:

выделить предмет одежды

классифицировать:

верх (футболка, худи, рубашка…)

низ (джинсы, брюки…)

обувь

аксессуары

проанализировать:

цветовую палитру

стиль (casual, street, classic)

3.3 Генерация образов

Модель создаёт:

1 фото на 1 образ

3–6 образов на один запрос

изображения моделей-фантомов (без лица или с заменой лиц, чтобы избежать приватности)

3.4 Ответ пользователю

Бот отправляет:

галерею изображений образов

описание:

что именно используется

стиль

советы по комбинациям

📌 4. Telegram Bot
4.1 Основные команды

/start — запуск, показывает главное меню

/look — собрать образ

/help — справка

4.2 Кнопки
{
"keyboard": [
[
{ "text": "Создать образ 👗", "web_app": { "url": "https://yourapp.com" } }
]
]
}

4.3 Вебхук/Long polling

Python: aiogram / python-telegram-bot

Node.js: grammY, Telegraf

📌 5. Telegram WebApp

Веб-приложение должно:

UI

Экран загрузки одежды

Галерея добавленных предметов

Кнопка «Сгенерировать образы»

API Вызовы WebApp → Backend
POST /api/upload
POST /api/generate
GET /api/user/clothes

Авторизация

через initData Telegram WebApp

проверка подписи hash

📌 6. Backend

Рекомендуемые технологии:

FastAPI (Python) — простая интеграция с ML

Node.js + NestJS — если нужен масштабируемый backend

6.1 Основные endpoints
Загрузка
POST /api/upload
Body: multipart/form-data (image)
Response: { id, url, type, color, embedding }

Генерация образов
POST /api/generate
Body: { userId, clothes: [IDs] }
Response: { outfits: [{ id, url, description }] }

Получение гардероба
GET /api/clothes

📌 7. AI Pipeline
7.1 Классификация одежды

Используем:

OpenAI Vision

или CLIP + кастомный классификатор

Выход:

{
"type": "tshirt",
"colors": ["white"],
"style": "casual"
}

7.2 Embeddings

Использовать OpenAI embeddings:

хранение в PostgreSQL + pgvector

поиск аналогичных предметов

подбор совместимых по цветам и стилю

7.3 Генерация аутфитов

Используем:

OpenAI Image Generation (DALL·E)

или Stable Diffusion

Prompt-шаблон:

Create a full-body outfit using the provided clothing items.
Combine them into stylish, modern outfit composition.
Photographic realism, studio lighting, no face details.
Clothes:

- item 1: white hoodie
- item 2: blue jeans
- item 3: white sneakers

Готовые изображения отправляем в Telegram.

📌 8. Хранение данных (DB)
Таблицы
users

id

tg_id

created_at

clothes

id

user_id

image_url

type

colors

embedding (vector)

outfits

id

user_id

image_url

description

created_at

📌 9. Безопасность

Проверка подписи WebApp (hash)

Хранение изображений в приватных S3-бакетах

Ограничения размера файла

Антиспам для генераций

📌 10. Возможности для улучшения

Рекомендации по покупке недостающих вещей

Виртуальная примерка

Анализ сезонности

История луков

Стилисты-помощники

📌 11. Пример полного workflow

Пользователь нажимает «Создать образ»

WebApp открывается → пользователь загружает фото одежды

Backend → Vision Model → классификация

Backend → Embeddings → построение совместимых комбинаций

Backend → Image Model → генерация образов

Telegram Bot отправляет изображения + описание
