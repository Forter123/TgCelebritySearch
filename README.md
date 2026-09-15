TgCelebritySearch — бот по подбору селеб для рекламных связок

Что это

Telegram-бот, который по вводным (ГЕО, вертикаль, референс, количество) находит через AI кандидатов-селебрити под рекламную связку и сверяет их с уже использованными в Kaiten, отдавая краткую сводку и Excel-таблицу.

Где лежит проект

Единственная площадка — /srv/forter/TgCelebritySearch, ветка main, запуск python bot.py (процесс поднимается вручную через nohup, без systemd).

Как проходит один поиск

1. Ввод GEO → референс (опционально) → количество кандидатов (FSM-диалог) — bot.py (SearchFlow)
2. Анализ GEO под вертикаль — Prompt 1 через AI с web-поиском — prompts.py / ai_client.py
3. Подбор кандидатов по строгой JSON-схеме — Prompt 2 — prompts.py / ai_client.py
4. Сверка имён кандидатов с Kaiten (что уже использовалось, что новое) — kaiten_client.py
5. Сборка сводки в чат + Excel-файла со всеми полями — export.py

Ядро бота

- bot.py — точка входа: поднимает БД, регисlling; здесь же все FSM-сценарии(SearchFlow, FeedbackFlow) и хендлеры
- db.py — SQLite только для /feedback-замета подбор, ни на дедуп не влияет
- ai_client.py — обёртка над OpenAI Responses API с web_search 

Сценарии в bot.py

- cmd_start / cmd_help — /start, /help, инструкция
- SearchFlow (ask_geo → ask_reference → askой поиск, кнопка «🔍 Поиск селеб»
- cmd_popular_summary — кнопка «📊 Сводка популярных селеб в работе», отдельный сценарий без FSM
- FeedbackFlow (ask_feedback_name → результривязана к GEO/вертикали последнего поиска в чате

Kaiten-интеграция (kaiten_client.py)

- list_board_cards / get_card — полное сканирование доски «Проекты Баинг» (board_id захардкожен в
  BUYER_TASKS_BOARD_ID) — Kaiten API ищет ищет только по заголовкам, поэтому полнотекстового поиска нет, читаем всё
- extract_buyer_task_fields — парсинг markdown pipe-таблиц из описания карточки (ГЕО, Селеба)
- clean_celeb_names + JUNK_NAME_RE — чистка мусора в поле «Селеба» (плейсхолдеры, нумерованные списки из нескольких имён)
- _names_similar / _dedupe_similar_celebs — fuzzy-дедуп написаний одного имени (токен-Jaccard + difflib)
- summarize_popular_celebs() / match_candidates_against_kaiten() — две точки входа наружу, дальше используются в
  bot.py

Генерация и экспорт (export.py)

- parse_candidates_json — снятие markdown-обёртки и парсинг JSON-ответа модели
- build_excel / build_kaiten_sheet — сборка Excel по кандидатам + отдельный лист сверки с Kaiten
- build_popular_celebs_excel — отдельная Excel-сводка для кнопки «📊»
- format_summary / format_candidate_card — текстовые сообщения в Telegram (HTML-разметка)

Переменные окружения (.env)

- TELEGRAM_BOT_TOKEN — токен бота
- OPENAI_API_KEY — подбор кандидатов + анализ GEO (web_search)
- KAITEN_API_KEY — доступ к Kaiten API (Authorization: Bearer)

Доступ

Без ролевой модели — бот открыт всем, у кого есть токен/ссылка на него (внутренний тестовый бот @Test_Creos_Bot),
проверок доступа в коде нет.