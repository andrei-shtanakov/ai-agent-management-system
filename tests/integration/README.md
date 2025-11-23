# Integration Tests

Интеграционные тесты для AI Agent Management System, использующие Podman или Docker Compose для запуска реальных сервисов.

## Требования

### Вариант 1: Podman (рекомендуется)
```bash
# macOS
brew install podman
pip install podman-compose

# Запустить Podman machine (только для macOS)
podman machine init
podman machine start
```

### Вариант 2: Docker
```bash
# macOS
brew install docker docker-compose
```

## Настройка

1. Создать `.env` файл из примера:
```bash
cp .env.example .env
```

2. Заполнить необходимые переменные в `.env`:
```bash
# Обязательные
POSTGRES_PASSWORD=your_secure_password
RABBITMQ_PASSWORD=your_secure_password
RABBITMQ_USER=agent_user

# Опциональные для некоторых тестов
ANTHROPIC_API_KEY=your_api_key
OPENAI_API_KEY=your_api_key
```

## Запуск тестов

### Быстрый запуск
```bash
./scripts/run-integration-tests.sh
```

### Запуск конкретного теста
```bash
pytest tests/integration/test_agent_creation.py::test_agent_creation_from_template -v
```

### Запуск с подробным выводом
```bash
pytest tests/integration/ -v -s
```

### Запуск только быстрых тестов
```bash
pytest tests/integration/ -m "integration and not slow"
```

## Структура тестов

### test_agent_creation.py
Тесты создания агентов:
- ✅ Создание агента из валидного шаблона
- ✅ Регистрация агента в системе
- ✅ Сохранение состояния в PostgreSQL
- ✅ Кеширование в Redis
- ✅ Обработка невалидных шаблонов
- ✅ Создание нескольких агентов
- ✅ Persistence при перезапуске

### test_task_execution.py (TODO)
Тесты выполнения задач:
- Отправка задачи агенту
- Получение результата
- Timeout handling
- Error handling

### test_concurrent_execution.py (TODO)
Тесты параллельного выполнения:
- Запуск нескольких агентов
- Consensus алгоритм
- Majority voting

### test_rag.py (TODO)
Тесты RAG сервиса:
- Индексация документов
- Поиск по векторной БД
- Embedding service интеграция

### test_human_approval.py
Тесты human-in-the-loop:
- ✅ Basic approval workflow (request → operator response → agent receives)
- ✅ Approval rejection by operator
- ✅ Approval timeout handling
- ✅ Multiple operators (first responder wins)
- ✅ Approval with rich context and cost
- ✅ WebSocket reconnection
- ✅ Metrics tracking for approvals
- ✅ Message persistence to PostgreSQL

## Как работают тесты

### Fixtures

**`integration_services`** (session scope):
- Запускает необходимые сервисы через podman-compose/docker-compose
- Ждет пока сервисы станут healthy
- Предоставляет connection info для тестов
- Автоматически очищает после всех тестов

**`compose_command`** (session scope):
- Определяет доступную команду (podman-compose или docker-compose)
- Пропускает тесты если ни одна не найдена

**`compose_project_name`** (session scope):
- Генерирует уникальное имя проекта для изоляции тестов

### Изоляция тестов

Каждый тестовый запуск использует:
- Уникальное имя проекта compose
- Отдельные volumes для данных
- Автоматическую очистку после завершения

### Подключение к сервисам

Тесты подключаются к сервисам через localhost:
```python
integration_services = {
    "postgres_host": "localhost",
    "postgres_port": 5432,
    "redis_host": "localhost",
    "redis_port": 6379,
    "rabbitmq_host": "localhost",
    "rabbitmq_port": 5672,
    "qdrant_host": "localhost",
    "qdrant_port": 6333,
}
```

## Отладка

### Просмотр логов сервисов
```bash
# Podman
podman-compose -p agent-test-<timestamp> logs -f

# Docker
docker-compose -p agent-test-<timestamp> logs -f
```

### Проверка статуса сервисов
```bash
# Podman
podman-compose -p agent-test-<timestamp> ps

# Docker
docker-compose -p agent-test-<timestamp> ps
```

### Подключение к базе данных
```bash
# Podman
podman-compose -p agent-test-<timestamp> exec postgres psql -U agent_user agent_system

# Docker
docker-compose -p agent-test-<timestamp> exec postgres psql -U agent_user agent_system
```

### Ручная очистка
Если тесты прервались и контейнеры остались:
```bash
# Найти проекты
podman-compose ps -a | grep agent-test

# Удалить конкретный проект
podman-compose -p agent-test-<timestamp> down -v

# Удалить все тестовые проекты
for project in $(podman ps -a --format "{{.Names}}" | grep agent-test); do
    podman-compose -p $project down -v
done
```

## Troubleshooting

### Ошибка: "Neither podman-compose nor docker-compose is available"
Установите один из инструментов (см. раздел Требования)

### Ошибка: ".env file not found"
Создайте .env файл из .env.example и заполните переменные

### Ошибка: "Services failed to become healthy within timeout"
- Проверьте что у вас достаточно ресурсов (CPU, RAM)
- Увеличьте timeout в conftest.py
- Проверьте логи сервисов

### Ошибка: "Port already in use"
- Остановите другие запущенные контейнеры
- Или измените порты в docker-compose.yml

### Тесты падают с connection errors
- Убедитесь что сервисы запущены: `podman-compose ps`
- Проверьте health checks: `podman-compose ps --format json`
- Проверьте логи: `podman-compose logs`

## CI/CD Integration

Для запуска в CI/CD (GitHub Actions, GitLab CI, etc.):

```yaml
# .github/workflows/integration-tests.yml
name: Integration Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-asyncio
      
      - name: Create .env file
        run: |
          echo "POSTGRES_PASSWORD=test_password" >> .env
          echo "RABBITMQ_PASSWORD=test_password" >> .env
          echo "RABBITMQ_USER=agent_user" >> .env
      
      - name: Run integration tests
        run: ./scripts/run-integration-tests.sh
```

## Best Practices

1. **Изоляция**: Каждый тест должен быть независимым
2. **Cleanup**: Всегда очищайте созданные данные
3. **Timeouts**: Используйте разумные timeouts для async операций
4. **Fixtures**: Переиспользуйте fixtures для общей логики
5. **Markers**: Используйте pytest markers для категоризации тестов
6. **Assertions**: Делайте четкие и понятные assertions с сообщениями

## Производительность

Типичное время выполнения:
- Запуск сервисов: ~30-60 секунд
- test_agent_creation.py: ~5-10 секунд
- Полный набор тестов: ~2-5 минут
- Cleanup: ~10-20 секунд

Для ускорения:
- Используйте session-scoped fixtures
- Группируйте связанные тесты
- Используйте pytest-xdist для параллельного запуска
