# 🚀 Быстрый старт AI Agent Management System

## Выбор окружения

Система поддерживает два режима развертывания:

- **🔧 Podman** - Рекомендуется для локальной разработки и тестирования
- **☸️ Minikube** - Рекомендуется для production-like окружения и тестирования Kubernetes

## Вариант 1: Podman (Разработка)

### Запуск за 5 минут

#### Шаг 1: Подготовка окружения

```bash
# Перейдите в директорию проекта
cd ai-agent-management-system

# Создайте .env файл из примера
cp .env.example .env
```

#### Шаг 2: Настройка API ключей

Отредактируйте `.env` файл и добавьте ваши API ключи:

```bash
# LLM API Keys (хотя бы один обязателен)
ANTHROPIC_API_KEY=sk-ant-xxxxx
OPENAI_API_KEY=sk-xxxxx

# Database passwords (сгенерируйте сильные пароли)
POSTGRES_PASSWORD=your_secure_password_here
RABBITMQ_PASSWORD=your_secure_password_here

# CORS (для production укажите ваш домен)
CORS_ORIGINS=http://localhost:3000

# Optional
GRAFANA_PASSWORD=admin
LOG_LEVEL=INFO
MAX_CONCURRENT_AGENTS=20
```

**Генерация безопасных паролей:**
```bash
# macOS/Linux
openssl rand -base64 32

# Или используйте любой генератор паролей
```

#### Шаг 3: Запуск

```bash
# Запустите все сервисы
podman-compose up -d

# Проверьте статус (все должны быть "Up")
podman-compose ps

# Просмотр логов (опционально)
podman-compose logs -f

# Или логи конкретного сервиса
podman-compose logs -f orchestrator
```

**Ожидаемый вывод:**
```
NAME                    STATUS      PORTS
postgres                Up          5432
redis                   Up          6379
rabbitmq                Up          5672, 15672
qdrant                  Up          6333
orchestrator            Up          8003
api-gateway             Up          8000
human-proxy             Up          8004
rag-service             Up          8002
embedding-service       Up          8005
web-ui                  Up          3000
prometheus              Up          9090
grafana                 Up          3001
```

#### Шаг 4: Проверка работоспособности

```bash
# Проверьте health endpoints
curl http://localhost:8000/health  # API Gateway
curl http://localhost:8003/health  # Orchestrator
curl http://localhost:8004/health  # Human Proxy
curl http://localhost:8002/health  # RAG Service

# Все должны вернуть {"status": "healthy"}
```

#### Шаг 5: Доступ к интерфейсам

После запуска откройте в браузере:

- **Web UI**: http://localhost:3000
- **API Gateway**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **RabbitMQ Management**: http://localhost:15672 (guest/guest)
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001 (admin/admin)

## Вариант 2: Minikube (Production-like)

### Запуск за 10 минут

#### Шаг 1: Установка Minikube

**macOS:**
```bash
brew install minikube kubectl
```

**Linux:**
```bash
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube
```

#### Шаг 2: Запуск Minikube

```bash
# Запустите Minikube с достаточными ресурсами
minikube start --cpus=4 --memory=8192 --disk-size=20g

# Проверьте статус
minikube status

# Включите необходимые addons
minikube addons enable metrics-server
minikube addons enable ingress
```

#### Шаг 3: Подготовка конфигурации

```bash
# Создайте .env файл
cp .env.example .env

# Отредактируйте .env и добавьте API ключи
nano .env
```

#### Шаг 4: Развертывание

```bash
# Запустите deployment скрипт
./deploy-minikube.sh

# Скрипт выполнит:
# 1. Создание namespace
# 2. Создание secrets из .env
# 3. Развертывание StatefulSets (БД)
# 4. Развертывание Deployments (сервисы)
# 5. Создание Services
# 6. Настройка HPA (автомасштабирование)
```

#### Шаг 5: Проверка развертывания

```bash
# Проверьте pod'ы
kubectl get pods -n ai-agents

# Все pod'ы должны быть в статусе "Running"
# Подождите 2-3 минуты для полной инициализации

# Проверьте services
kubectl get services -n ai-agents

# Проверьте HPA (автомасштабирование)
kubectl get hpa -n ai-agents
```

#### Шаг 6: Доступ к сервисам

```bash
# Получите URL для API Gateway
minikube service api-gateway -n ai-agents --url

# Получите URL для Web UI
minikube service web-ui -n ai-agents --url

# Откройте Web UI в браузере
minikube service web-ui -n ai-agents
```

**Или используйте port-forward:**
```bash
# API Gateway
kubectl port-forward -n ai-agents service/api-gateway 8000:8000

# Web UI
kubectl port-forward -n ai-agents service/web-ui 3000:80

# Теперь доступно на localhost:8000 и localhost:3000
```

## Первый запуск задачи

### Через Web UI

1. **Откройте Web UI**
   ```bash
   # Podman
   open http://localhost:3000
   
   # Minikube
   minikube service web-ui -n ai-agents
   ```

2. **Подождите подключения**
   - Статус должен измениться на "Connected"
   - Вы увидите список доступных агентов

3. **Выберите агента**
   - Кликните на агента в списке слева
   - Например: "research_agent"

4. **Отправьте задачу**
   - Введите запрос в текстовое поле
   - Нажмите "Send" или Enter
   - Агент начнет обработку

5. **Получите результат**
   - Агент может ответить сразу
   - Или запросить подтверждение (approval)
   - Результат отобразится в чате

### Через API

#### Простая задача

```bash
# Создать задачу для research агента
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "research-001",
    "agent_template": "research_agent",
    "input": {
      "query": "Найди информацию о последних достижениях в области AI"
    },
    "priority": 5
  }'

# Ответ:
# {
#   "task_id": "research-001",
#   "status": "completed",
#   "result": {
#     "findings": "...",
#     "sources": [...]
#   }
# }

# Проверить статус задачи
curl http://localhost:8000/api/tasks/research-001
```

#### Список доступных агентов

```bash
# Получить список всех агентов
curl http://localhost:8000/api/agents

# Ответ:
# {
#   "agents": [
#     {
#       "id": "agent-uuid",
#       "name": "research_agent-abc123",
#       "template_name": "research_agent",
#       "status": "idle"
#     }
#   ]
# }
```

#### Список шаблонов

```bash
# Получить список всех шаблонов агентов
curl http://localhost:8000/api/templates

# Ответ:
# {
#   "templates": [
#     {
#       "name": "research_agent",
#       "description": "Deep research specialist",
#       "enabled": true
#     },
#     {
#       "name": "code_agent",
#       "description": "Software development expert",
#       "enabled": true
#     }
#   ]
# }
```

## Примеры использования

### 1. Конкурентный поиск с несколькими агентами

```bash
curl -X POST http://localhost:8000/api/tasks/concurrent \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "concurrent-search-001",
    "agent_templates": ["research_agent", "research_agent", "research_agent"],
    "input": {
      "query": "Сравни топ-3 AI фреймворка для агентов"
    },
    "evaluation_strategy": "best_of"
  }'
```

### 2. Запрос с RAG (поиск в knowledge base)

```bash
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "rag-query-001",
    "agent_template": "rag_agent",
    "input": {
      "query": "Как настроить систему мониторинга?",
      "collection": "documentation"
    }
  }'
```

### 3. Генерация кода

```bash
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "code-gen-001",
    "agent_template": "code_agent",
    "input": {
      "task": "Создай FastAPI эндпоинт для загрузки файлов",
      "language": "python"
    }
  }'
```

### 4. Создание нового агента динамически

```bash
curl -X POST http://localhost:8000/api/agents/generate \
  -H "Content-Type: application/json" \
  -d '{
    "requirements": "Создай агента для анализа финансовых отчетов. Агент должен уметь читать CSV файлы, вычислять статистики и создавать визуализации.",
    "name": "finance_analyst",
    "tools": ["code_execution", "data_visualization", "file_operations"]
  }'
```

## Управление агентами

### Список активных агентов

```bash
curl http://localhost:8000/api/agents
```

### Остановка агента

```bash
curl -X POST http://localhost:8000/api/agents/{agent_id}/stop
```

### Пауза агента

```bash
curl -X POST http://localhost:8000/api/agents/{agent_id}/pause
```

## Работа с RAG

### Загрузка документов в knowledge base

```bash
# Поместите документы в директорию
cp your_documents/* ./documents/

# Индексация автоматически начнется при старте RAG сервиса
# Или вручную через API:
curl -X POST http://localhost:8002/api/documents/index \
  -H "Content-Type: application/json" \
  -d '{
    "collection": "documentation",
    "documents_path": "/documents"
  }'
```

### Поиск в knowledge base

```bash
curl -X POST http://localhost:8002/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How to configure monitoring?",
    "collection": "documentation",
    "top_k": 5
  }'
```

## Мониторинг

### Проверка здоровья сервисов

```bash
# Orchestrator
curl http://localhost:8003/health

# RAG Service
curl http://localhost:8002/health

# Human Proxy
curl http://localhost:8004/health

# API Gateway
curl http://localhost:8000/health
```

### Просмотр метрик

```bash
# Prometheus метрики
curl http://localhost:9090/api/v1/query?query=agent_tasks_total

# Или откройте Grafana
open http://localhost:3001
```

## Создание нового агента

### Метод 1: Редактирование templates.yaml

1. **Откройте файл шаблонов**
   ```bash
   nano agents/templates.yaml
   ```

2. **Добавьте новый шаблон**
   ```yaml
   - name: "my_custom_agent"
     description: "Описание вашего агента"
     system: false
     system_prompt: |
       Вы специализированный агент для...
       
       Ваши обязанности:
       1. ...
       2. ...
     model: "claude-sonnet-4-20250514"
     provider: "anthropic"
     tools:
       - web_search
       - file_operations
     max_iterations: 10
     temperature: 0.7
     max_tokens: 4000
     enabled: true
     tags:
       - custom
   ```

3. **Применить изменения**
   
   **Podman:**
   ```bash
   # Перезапустите orchestrator
   podman-compose restart orchestrator
   
   # Или подождите 30 секунд (hot-reload)
   ```
   
   **Minikube:**
   ```bash
   # Перезапустите deployment
   kubectl rollout restart deployment/orchestrator -n ai-agents
   
   # Проверьте статус
   kubectl rollout status deployment/orchestrator -n ai-agents
   ```

4. **Проверьте доступность**
   ```bash
   # Проверьте что агент появился в списке
   curl http://localhost:8000/api/templates | grep my_custom_agent
   ```

### Метод 2: Динамическая генерация через API

```bash
# Создайте агента через API
curl -X POST http://localhost:8000/api/agents/generate \
  -H "Content-Type: application/json" \
  -d '{
    "requirements": "Создай агента для анализа финансовых отчетов. Агент должен уметь читать CSV файлы, вычислять статистики и создавать визуализации.",
    "name": "finance_analyst",
    "tools": ["code_execution", "data_visualization", "file_operations"]
  }'

# Система автоматически:
# 1. Создаст system_prompt
# 2. Выберет подходящую модель
# 3. Настроит параметры
# 4. Добавит в templates.yaml
```

## Отладка

### Podman

#### Просмотр логов

```bash
# Все сервисы
podman-compose logs -f

# Конкретный сервис
podman-compose logs -f orchestrator
podman-compose logs -f human-proxy
podman-compose logs -f rag-service

# Последние 100 строк
podman-compose logs --tail=100 orchestrator

# Поиск ошибок
podman-compose logs orchestrator | grep -i error
```

#### Подключение к базе данных

```bash
# PostgreSQL
podman-compose exec postgres psql -U agent_user -d agent_management

# Полезные SQL команды:
# \dt - список таблиц
# \d conversations - структура таблицы
# SELECT * FROM conversations LIMIT 10;

# Redis CLI
podman-compose exec redis redis-cli

# Полезные Redis команды:
# KEYS * - все ключи
# GET agent:uuid - получить значение
# FLUSHALL - очистить все (осторожно!)
```

#### Проверка контейнеров

```bash
# Статус всех контейнеров
podman-compose ps

# Детальная информация
podman inspect <container-name>

# Использование ресурсов
podman stats

# Проверка сети
podman network inspect ai-agent-management-system_default
```

#### Очистка и перезапуск

```bash
# Остановить все сервисы
podman-compose down

# Удалить volumes (ВНИМАНИЕ: удалит все данные!)
podman-compose down -v

# Пересобрать образы
podman-compose build --no-cache

# Запустить заново
podman-compose up -d

# Полная очистка (включая образы)
podman-compose down -v --rmi all
podman system prune -a
```

### Minikube

#### Просмотр логов

```bash
# Логи pod'а
kubectl logs -n ai-agents <pod-name>

# Следить за логами в реальном времени
kubectl logs -n ai-agents <pod-name> -f

# Логи всех pod'ов deployment
kubectl logs -n ai-agents deployment/orchestrator

# Последние 100 строк
kubectl logs -n ai-agents <pod-name> --tail=100

# Логи предыдущего pod'а (если был перезапуск)
kubectl logs -n ai-agents <pod-name> --previous
```

#### Проверка состояния

```bash
# Все ресурсы в namespace
kubectl get all -n ai-agents

# Детальная информация о pod'е
kubectl describe pod -n ai-agents <pod-name>

# События (полезно для диагностики)
kubectl get events -n ai-agents --sort-by='.lastTimestamp'

# Использование ресурсов
kubectl top pods -n ai-agents
kubectl top nodes
```

#### Подключение к pod'у

```bash
# Выполнить команду в pod'е
kubectl exec -n ai-agents <pod-name> -- <command>

# Интерактивная оболочка
kubectl exec -it -n ai-agents <pod-name> -- /bin/bash

# PostgreSQL
kubectl exec -it -n ai-agents postgres-0 -- psql -U agent_user -d agent_management

# Redis
kubectl exec -it -n ai-agents redis-0 -- redis-cli
```

#### Перезапуск сервисов

```bash
# Перезапустить deployment
kubectl rollout restart deployment/orchestrator -n ai-agents

# Проверить статус rollout
kubectl rollout status deployment/orchestrator -n ai-agents

# Откатить к предыдущей версии
kubectl rollout undo deployment/orchestrator -n ai-agents

# История rollout
kubectl rollout history deployment/orchestrator -n ai-agents
```

#### Очистка

```bash
# Удалить все ресурсы в namespace
kubectl delete namespace ai-agents

# Пересоздать
./deploy-minikube.sh

# Остановить Minikube
minikube stop

# Удалить Minikube кластер
minikube delete

# Создать новый кластер
minikube start --cpus=4 --memory=8192
```

## Часто задаваемые вопросы

### Общие вопросы

**Q: Какой вариант выбрать - Podman или Minikube?**

A: 
- **Podman** - для локальной разработки, быстрого тестирования, ограниченных ресурсов
- **Minikube** - для production-like тестирования, Kubernetes опыта, автомасштабирования

**Q: Сколько ресурсов нужно?**

A:
- **Podman**: Минимум 8GB RAM, 4 CPU cores, 20GB disk
- **Minikube**: Минимум 16GB RAM, 4 CPU cores, 30GB disk

**Q: Нужны ли оба API ключа (Anthropic и OpenAI)?**

A: Нет, достаточно одного. Но наличие обоих дает больше гибкости в выборе моделей.

### Проблемы с запуском

**Q: Агент не создается, что делать?**

A: 
1. Проверьте логи orchestrator: `podman-compose logs orchestrator`
2. Убедитесь что шаблон существует: `cat agents/templates.yaml | grep <agent-name>`
3. Проверьте API ключи в .env
4. Проверьте что `enabled: true` в шаблоне

**Q: Human Proxy не подключается через WebSocket?**

A:
1. Проверьте что порт 8004 доступен: `curl http://localhost:8004/health`
2. Проверьте CORS настройки в .env: `CORS_ORIGINS=http://localhost:3000`
3. Проверьте логи: `podman-compose logs human-proxy`
4. Попробуйте другой браузер (некоторые блокируют WebSocket)

**Q: RAG Service не индексирует документы?**

A:
1. Проверьте Qdrant: `curl http://localhost:6333/collections`
2. Проверьте Embedding Service: `curl http://localhost:8005/health`
3. Проверьте формат файла (поддерживаются: PDF, TXT, MD, DOCX)
4. Проверьте размер файла (макс 100MB)

**Q: Podman контейнеры не запускаются?**

A:
1. Проверьте что Podman установлен: `podman --version`
2. Проверьте что podman-compose установлен: `podman-compose --version`
3. Проверьте порты не заняты: `lsof -i :8000`
4. Попробуйте пересобрать: `podman-compose build --no-cache`

**Q: Minikube pod'ы в состоянии Pending?**

A:
1. Проверьте ресурсы: `kubectl top nodes`
2. Увеличьте ресурсы Minikube: `minikube stop && minikube start --cpus=6 --memory=12288`
3. Проверьте события: `kubectl get events -n ai-agents`
4. Проверьте PVC: `kubectl get pvc -n ai-agents`

### Производительность

**Q: Как ограничить costs?**

A:
1. Установите `MAX_CONCURRENT_AGENTS=5` в .env
2. Используйте более дешевые модели (claude-haiku вместо claude-sonnet)
3. Настройте approval для дорогих операций
4. Уменьшите `max_tokens` в шаблонах агентов

**Q: Система работает медленно?**

A:
1. Проверьте использование ресурсов: `podman stats` или `kubectl top pods`
2. Увеличьте ресурсы для контейнеров в docker-compose.yml
3. Используйте SSD вместо HDD
4. Уменьшите `max_iterations` в шаблонах агентов

**Q: RAG поиск медленный?**

A:
1. Уменьшите `top_k` (количество результатов)
2. Используйте фильтры по метаданным
3. Увеличьте ресурсы для Qdrant
4. Рассмотрите GPU для Embedding Service

### Данные и хранение

**Q: Где хранятся документы для RAG?**

A: В директории `./documents/` которая маунтится в RAG сервис. Или загружайте через API.

**Q: Как сохранить данные при перезапуске?**

A:
- **Podman**: Данные в volumes, не используйте `podman-compose down -v`
- **Minikube**: Данные в PersistentVolumes, проверьте `kubectl get pv`

**Q: Как сделать backup?**

A:
```bash
# Podman - backup PostgreSQL
podman-compose exec postgres pg_dump -U agent_user agent_management > backup.sql

# Minikube - backup PostgreSQL
kubectl exec -n ai-agents postgres-0 -- pg_dump -U agent_user agent_management > backup.sql
```

### Безопасность

**Q: Безопасно ли для production?**

A: Текущая конфигурация для development. Для production:
1. Измените все пароли на сильные
2. Настройте CORS на конкретные домены
3. Добавьте TLS/SSL
4. Используйте secrets management (Vault)
5. Настройте network policies в Kubernetes
6. Включите authentication/authorization

**Q: Как защитить API?**

A: Добавьте API key authentication в API Gateway или используйте OAuth2/JWT tokens.

## Полезные команды

### Podman

```bash
# Статус всех сервисов
podman-compose ps

# Перезапуск конкретного сервиса
podman-compose restart orchestrator

# Просмотр логов
podman-compose logs -f orchestrator

# Проверка health
curl http://localhost:8000/health

# Остановка всех сервисов
podman-compose down

# Запуск с пересборкой
podman-compose up -d --build

# Использование ресурсов
podman stats
```

### Minikube

```bash
# Статус кластера
minikube status

# Статус pod'ов
kubectl get pods -n ai-agents

# Логи pod'а
kubectl logs -n ai-agents <pod-name> -f

# Перезапуск deployment
kubectl rollout restart deployment/orchestrator -n ai-agents

# Доступ к сервису
minikube service api-gateway -n ai-agents

# Port forwarding
kubectl port-forward -n ai-agents service/api-gateway 8000:8000

# Использование ресурсов
kubectl top pods -n ai-agents

# Dashboard
minikube dashboard
```

## Следующие шаги

### Изучите документацию

- [README.md](./README.md) - Обзор системы и компонентов
- [TECHNICAL_SPEC.md](./TECHNICAL_SPEC.md) - Техническая спецификация
- [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) - Детальная архитектура
- [docs/API_DOCUMENTATION.md](./docs/API_DOCUMENTATION.md) - API документация
- [docs/DEPLOYMENT.md](./docs/DEPLOYMENT.md) - Production deployment

### Изучите агентов

- [agents/README.md](./agents/README.md) - Создание и настройка агентов
- [agents/templates.yaml](./agents/templates.yaml) - Шаблоны агентов
- Создайте своего первого агента
- Экспериментируйте с параметрами (temperature, max_iterations)

### Попробуйте примеры

```bash
# Запустите примеры из директории examples/
python examples/agent_factory_demo.py
python examples/rag_service_demo.py
python examples/human_proxy_demo.py

# Откройте HTML примеры в браузере
open examples/human_proxy_client.html
```

### Настройте мониторинг

1. Откройте Grafana: http://localhost:3001
2. Добавьте Prometheus data source
3. Импортируйте dashboard из `monitoring/grafana/dashboards/`
4. Настройте alerts для критических метрик

### Интегрируйте с вашим приложением

```python
import httpx

# Создайте задачу
async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8000/api/tasks",
        json={
            "task_id": "my-task-001",
            "agent_template": "research_agent",
            "input": {"query": "Your query here"}
        }
    )
    result = response.json()
    print(result)
```

### Подготовьте к production

1. Измените все пароли в .env
2. Настройте CORS для вашего домена
3. Добавьте TLS/SSL сертификаты
4. Настройте backup для PostgreSQL
5. Настройте monitoring и alerting
6. Добавьте authentication/authorization
7. Проведите load testing

## Поддержка

### При возникновении проблем

1. **Проверьте логи**
   ```bash
   # Podman
   podman-compose logs <service-name>
   
   # Minikube
   kubectl logs -n ai-agents <pod-name>
   ```

2. **Проверьте health endpoints**
   ```bash
   curl http://localhost:8000/health
   curl http://localhost:8003/health
   curl http://localhost:8004/health
   curl http://localhost:8002/health
   ```

3. **Проверьте конфигурацию**
   ```bash
   cat .env | grep -v "^#" | grep -v "^$"
   ```

4. **Проверьте ресурсы**
   ```bash
   # Podman
   podman stats
   
   # Minikube
   kubectl top pods -n ai-agents
   kubectl top nodes
   ```

### Получите помощь

- Создайте issue в репозитории с:
  - Описанием проблемы
  - Логами сервисов
  - Версией системы (Podman/Minikube)
  - Шагами для воспроизведения

- Проверьте существующие issues
- Прочитайте troubleshooting секцию в README.md

## Дополнительные ресурсы

- **Примеры**: `examples/` - Рабочие примеры использования
- **Тесты**: `tests/` - Интеграционные и unit тесты
- **Мониторинг**: `monitoring/` - Конфигурация Prometheus и Grafana
- **Kubernetes**: `k8s/` - Kubernetes манифесты
- **Документация**: `docs/` - Детальная документация

---

**Готово! Система запущена и готова к использованию! 🎉**

Начните с простой задачи через Web UI или API, затем экспериментируйте с разными агентами и параметрами.
