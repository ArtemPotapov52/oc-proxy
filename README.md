# OC Proxy — прокси для OpenCode Free Models

Прокси-сервер, который даёт доступ к бесплатным AI моделям OpenCode через
OpenAI-совместимый API. Позволяет использовать `deepseek-v4-flash-free`
и другие free-модели из любых инструментов (Hermes, Cursor, Continue.dev и т.д.)
без rate limit и без API ключа.

## Как это работает

OpenCode TUI использует внутренний API `https://opencode.ai/zen/v1` для доступа
к бесплатным моделям. Этот API требует специфических заголовков аутентификации,
которые OpenCode binary получает при установке.

Прокси:
1. Читает токен из `~/.local/share/opencode/auth.json` (создаётся OpenCode при первом запуске)
2. Принимает стандартные OpenAI-запросы
3. Добавляет все необходимые заголовки (`x-opencode-*`, `Authorization`)
4. Проксирует запрос на `https://opencode.ai/zen/v1`
5. Возвращает ответ в формате OpenAI

## Установка

### 1. Клонировать репозиторий

```bash
git clone https://github.com/ArtemPotapov52/oc-proxy.git
cd oc-proxy
```

### 2. Установить зависимости

```bash
pip install -r requirements.txt
```

### 3. Убедиться, что OpenCode установлен

Прокси использует токен из конфига OpenCode. Если OpenCode ещё не установлен:

```bash
npm install -g opencode-ai
```

Токен появится автоматически после первого запуска `opencode`.

## Запуск

### Вручную

```bash
python3 oc_proxy.py
```

По умолчанию слушает на `127.0.0.1:8099`. Порт можно изменить через переменную
окружения `OC_PROXY_PORT`:

```bash
OC_PROXY_PORT=9000 python3 oc_proxy.py
```

### Автоматически (macOS)

```bash
# Отредактировать пути в plist-файле
sed -i '' 's|/path/to/oc_proxy.py|'"$(pwd)"'/oc_proxy.py|g' com.opencode.oc-proxy.plist
sed -i '' 's|/path/to/project|'"$(pwd)"'|g' com.opencode.oc-proxy.plist

# Установить сервис
cp com.opencode.oc-proxy.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.opencode.oc-proxy.plist
```

Проверить, что сервис запущен:

```bash
launchctl list | grep oc-proxy
```

Остановить:

```bash
launchctl unload ~/Library/LaunchAgents/com.opencode.oc-proxy.plist
```

## Использование

### curl

```bash
curl http://localhost:8099/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-v4-flash-free",
    "messages": [{"role": "user", "content": "Привет!"}],
    "stream": true
  }'
```

### Python (openai)

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8099/v1",
    api_key="",  # не требуется
)

response = client.chat.completions.create(
    model="deepseek-v4-flash-free",
    messages=[{"role": "user", "content": "Привет!"}],
)
print(response.choices[0].message.content)
```

### Hermes

В `~/.hermes/config.yaml` — добавь несколько провайдеров для разных free моделей
и переключайся между ними через `hermes switch -p "OC Proxy (big-pickle)"`:

```yaml
custom_providers:
- name: OC Proxy (deepseek-free)
  base_url: http://localhost:8099/v1
  api_key: ''
  model: deepseek-v4-flash-free
- name: OC Proxy (big-pickle)
  base_url: http://localhost:8099/v1
  api_key: ''
  model: big-pickle
- name: OC Proxy (qwen-free)
  base_url: http://localhost:8099/v1
  api_key: ''
  model: qwen3.6-plus-free
- name: OC Proxy (minimax-free)
  base_url: http://localhost:8099/v1
  api_key: ''
  model: minimax-m2.5-free
- name: OC Proxy (nemotron-free)
  base_url: http://localhost:8099/v1
  api_key: ''
  model: nemotron-3-super-free

model:
  default: deepseek-v4-flash-free
  provider: OC Proxy (deepseek-free)
```

Переключиться на другую модель:

```bash
hermes switch -p "OC Proxy (big-pickle)"
```

## Доступные модели

Полный список моделей OpenCode:

```bash
curl http://localhost:8099/v1/models
```

Бесплатные модели (работают без rate limit):
- `deepseek-v4-flash-free` — DeepSeek V4 Flash, основная free модель
- `big-pickle` — маппится на DeepSeek V4 Flash, альтернативное имя
- `qwen3.6-plus-free` — Qwen 3.6 Plus
- `minimax-m2.5-free` — MiniMax M2.5
- `nemotron-3-super-free` — Nemotron 3 Super

## Порт

По умолчанию: `8099`. Переопределяется через `OC_PROXY_PORT`.

## Структура

```
oc-proxy/
├── oc_proxy.py                  # Прокси-сервер
├── requirements.txt             # Зависимости
├── com.opencode.oc-proxy.plist  # launchd конфиг для macOS
├── .gitignore
└── README.md
```

## Как это работает под капотом

OpenCode binary при каждом запросе к `zen/v1` отправляет:

- `Authorization: Bearer <токен из auth.json>`
- `x-opencode-client: cli`
- `x-opencode-project: <project_id>`
- `x-opencode-session: <session_id>`
- `x-opencode-request: <request_id>`

Без этих заголовков API возвращает `429 FreeUsageLimitError`. Прокси
автоматически генерирует session/request ID и подставляет остальные
заголовки из конфига OpenCode.

Токен берётся из файла `~/.local/share/opencode/auth.json`, который
создаётся OpenCode при установке. Прокси не требует отдельной регистрации.

## Лицензия

MIT
