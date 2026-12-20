# Aznob (Jarvis / Медуза)

**Единый локальный AI-ассистент «всё в одном».**

## 🚀 Быстрый старт

git clone https://github.com/aznabaevrasid-hue/aznob.git
cd aznob
pip install requests
python aznob.py

## ✨ Что умеет

- Время, дата
- Shell (whitelist команд)
- Чтение/запись файлов
- Память (SQLite)
- Веб-поиск (DuckDuckGo)
- Цены криптовалют (Binance)
- Paper-trading (виртуальный портфель)
- Проверка безопасности кода
- Защита от prompt-инъекций

## 💬 Использование

python aznob.py
Ты: время
Aznob: 14:32, 20.12.2026

Ты: цена BTCUSDT
Aznob: 103456.78

## 🔌 HTTP API

python aznob.py --api
# → http://127.0.0.1:8765/health

## 📁 Файлы

- aznob.py — главный код
- LICENSE — MIT
- requirements.txt — зависимости

## ⚠️ Честно

- «Кнопки бабло» нет
- Aznob не «всемогущ»
- Точность LLM зависит от модели

## Лицензия

MIT
