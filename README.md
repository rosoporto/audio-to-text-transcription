# Transcrib

Проект скачивает аудио из YouTube, транскрибирует локальные аудио/видеофайлы, приводит длинный текст к читаемому виду и при необходимости делает Markdown-саммари через OpenRouter.

## Возможности

- загрузка YouTube-видео, плейлистов и каналов через `yt-dlp`;
- сохранение YouTube-метаданных в `.info.json`;
- загрузка субтитров и авто-субтитров, если они доступны;
- обработка локальных видео: `.mp4`, `.mkv`, `.avi`, `.mov`, `.flv`, `.webm`;
- обработка локального аудио: `.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, `.aac`;
- извлечение аудио из видео через `ffmpeg`;
- транскрибация через OpenRouter STT или OpenAI Audio Transcriptions;
- автоматическая нарезка больших аудиофайлов на чанки для OpenRouter;
- локальное разбиение транскрипта на абзацы;
- форматирование уже готового `.txt` без повторной транскрибации;
- саммари через OpenRouter Chat Completions;
- цветной консольный лог, прогресс-бары и подробный `transcribe.log`.

## Структура проекта

```text
main.py                  # CLI-оркестратор
transcrib/config.py      # .env, модели, ключи, базовые URL
transcrib/logging_config.py
transcrib/media.py       # ffmpeg, расширения, чанки
transcrib/youtube.py     # yt-dlp загрузка
transcrib/transcription.py
transcrib/summary.py
transcrib/text_tools.py
pyproject.toml
transcribe.log
```

`main.py` намеренно тонкий: он разбирает аргументы и соединяет модули. Основная логика лежит в маленьких файлах, чтобы проект было проще читать и поддерживать.

## Установка

Нужны Python, `.venv` и `ffmpeg`. Для YouTube-загрузки и постобработки аудио `yt-dlp` тоже использует `ffmpeg`.

Проверка `ffmpeg`:

```bash
ffmpeg -version
```

Установка зависимостей:

```bash
uv sync
```

Если нужно поставить только YouTube-загрузчик:

```bash
uv pip install yt-dlp
```

## Настройка `.env`

Минимально для OpenRouter:

```env
OPENROUTER_API_KEY=ваш_ключ
```

Рекомендуемый OpenRouter-вариант:

```env
OPENROUTER_API_KEY=ваш_ключ
TRANSCRIPTION_PROVIDER=openrouter
TRANSCRIPTION_MODEL=openai/whisper-large-v3-turbo
TRANSCRIPTION_LANGUAGE=ru
SUMMARY_MODEL=openai/gpt-4.1-mini
```

Вариант для OpenAI-транскрибации:

```env
OPENAI_API_KEY=ваш_ключ
TRANSCRIPTION_PROVIDER=openai
TRANSCRIPTION_MODEL=whisper-1
```

Дополнительные настройки YouTube:

```env
DOWNLOAD_DIR=transcrib/material/youtube
YTDLP_AUDIO_FORMAT=mp3
YTDLP_SUB_LANGS=ru,en
```

## Основные команды

Обработать папку с локальными аудио/видео:

```bash
uv run python main.py "./transcrib/material"
```

Обработать один локальный файл:

```bash
uv run python main.py "./transcrib/material/audio.mp3"
```

Сделать транскрипт и саммари:

```bash
uv run python main.py "./transcrib/material" --summary
```

Сохранить сырой транскрипт без разбиения на абзацы:

```bash
uv run python main.py "./transcrib/material" --raw
```

## YouTube

Скачать YouTube-видео как аудио, затем сразу транскрибировать:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID"
```

Скачать, транскрибировать и сделать саммари:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --summary
```

Скачать YouTube только как справочник, без транскрибации и без API-расходов:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --skip-transcribe
```

Скачать в отдельную папку:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --download-dir "./transcrib/material/youtube"
```

Скачать плейлист:

```bash
uv run python main.py --url "https://www.youtube.com/playlist?list=PLAYLIST_ID" --summary
```

Скачать без субтитров:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --no-subs
```

Выбрать языки субтитров:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --sub-langs "ru,en,uk"
```

Выбрать аудиоформат:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --audio-format mp3
```

После загрузки рядом с аудио сохраняются `.info.json`, thumbnail и субтитры/авто-субтитры, если YouTube их отдает. Это удобно для личной базы знаний: можно хранить источник, дату, название, описание и ссылку вместе с транскриптом.

## Форматирование готового `.txt`

Если транскрипт уже есть и получилась простыня текста, повторно отправлять аудио в API не нужно:

```bash
uv run python main.py "./transcrib/material/kvn.txt"
```

Будет создан файл:

```text
kvn_readable.txt
```

Поменять суффикс:

```bash
uv run python main.py "./transcrib/material/kvn.txt" --formatted-suffix "_paragraphs"
```

Форматировать и сделать саммари:

```bash
uv run python main.py "./transcrib/material/kvn.txt" --summary
```

## Саммари

По умолчанию используется:

```text
openai/gpt-4.1-mini
```

Это практичный дефолт для русскоязычных транскриптов: модель достаточно сильная для структурирования длинного текста и обычно дешевле топовых редакторских моделей.

Выбрать модель в консоли:

```bash
uv run python main.py "./transcrib/material/kvn.txt" --summary --summary-model "openai/gpt-4.1-mini"
```

Более дорогой редакторский вариант:

```bash
uv run python main.py "./transcrib/material/kvn.txt" --summary --summary-model "anthropic/claude-sonnet-4.5"
```

Более экономный вариант для проверки:

```bash
uv run python main.py "./transcrib/material/kvn.txt" --summary --summary-model "google/gemini-2.5-flash"
```

Саммари сохраняется рядом с исходником:

```text
имя_файла_summary.md
```

## Большие файлы

OpenRouter STT принимает JSON с base64-аудио. Если отправить слишком большой файл одним запросом, можно получить Cloudflare ошибку:

```text
Worker exceeded resource limits
```

Скрипт автоматически режет файлы больше 24 MB на mp3-чанки примерно по 10 минут, отправляет их по одному и склеивает итоговый текст. Для этого нужен `ffmpeg`.

## Логи

Краткий цветной лог выводится в консоль. Подробный лог пишется в:

```text
transcribe.log
```

В логе видны выбранный провайдер, модель, путь файла, размер, команды `ffmpeg`, HTTP-статусы OpenRouter/OpenAI, расходы/usage, ошибки API и этапы `yt-dlp`.

## Частые ошибки

```text
FFmpeg не найден
```

Установите `ffmpeg` и добавьте его в `PATH`.

```text
Не установлен yt-dlp
```

Установите зависимость:

```bash
uv pip install yt-dlp
```

```text
No number after minus sign in JSON
```

Обычно это значит, что multipart-аудио отправили на JSON endpoint. Для OpenRouter проект использует JSON с base64-аудио, для OpenAI — стандартный multipart endpoint.

```text
Не найден OPENAI_API_KEY или OPENROUTER_API_KEY
```

Ключ нужен для транскрибации и саммари. Для режима `--url ... --skip-transcribe` ключ не нужен, потому что это только скачивание.

## Полезные сценарии

YouTube как справочник без API-расходов:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --skip-transcribe
```

YouTube в базу знаний с транскриптом и саммари:

```bash
uv run python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --summary
```

Папка длинных mp3 с автоматической нарезкой:

```bash
uv run python main.py "./transcrib/material" --summary
```

Только улучшить читаемость готового текста:

```bash
uv run python main.py "./transcrib/material/kvn.txt"
```

## Нужна версия под вашу задачу?

Это open-source lite-версия: она закрывает базовый поток `YouTube/аудио/видео -> текст -> абзацы -> саммари`. Если нужно встроить транскрибацию в рабочий процесс, можно доработать проект под конкретный сценарий: пакетная обработка архивов, Telegram-бот, Notion/Google Docs/CRM, очереди задач, личный кабинет, контроль расходов API, приватная установка на сервере, шаблоны саммари под интервью, лекции, звонки или YouTube-каналы.

Для такой адаптации проще связаться с автором проекта [@rosoporto](https://t.me/rosoporto/) и описать входные файлы, объемы, нужный формат результата и ограничения по приватности.
