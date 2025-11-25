# Руководство по развертыванию AI Agent Management System

## Быстрый старт

### Шаг 1: Предварительные требования

Убедитесь, что установлены:

```bash
# Docker и Docker Compose
docker --version  # >= 20.10
kubectl (Kubernetes) --version  # >= 2.0

# Git (опционально)
git --version

# Минимальные системные требования
# - CPU: 4 cores
# - RAM: 8GB (16GB рекомендуется)
# - Disk: 20GB свободного места
```

### Шаг 2: Настройка переменных окружения

```bash
# 1. Скопируйте пример конфигурации
cp .env.example .env

# 2. Отредактируйте .env файл
nano .env  # или vim, или любой редактор

# 3. ОБЯЗАТЕЛЬНО укажите ваши API ключи:
ANTHROPIC_API_KEY=sk-ant-your-actual-key-here
OPENAI_API_KEY=sk-your-actual-key-here  # опционально

# 4. Измените пароли по умолчанию:
POSTGRES_PASSWORD=your_secure_password
RABBITMQ_PASSWORD=your_secure_password
GRAFANA_PASSWORD=your_secure_password
```

### Шаг 3: Запуск системы

```bash
# Базовый запуск (без Grafana)
kubectl (Kubernetes) up -d

# Или с мониторингом (включая Grafana)
kubectl (Kubernetes) --profile monitoring up -d

# Проверка статуса
kubectl (Kubernetes) ps

# Просмотр логов
kubectl (Kubernetes) logs -f
```

### Шаг 4: Проверка работоспособности

```bash
# API Gateway
curl http://localhost:8000/health

# Orchestrator
curl http://localhost:8003/health

# RAG Service
curl http://localhost:8002/health

# RabbitMQ Management UI
open http://localhost:15672
# Login: agent_user / your_rabbitmq_password

# Prometheus
open http://localhost:9090

# Grafana (если запущен с --profile monitoring)
open http://localhost:3001
# Login: admin / your_grafana_password
```

### Шаг 5: Доступ к Web UI

```bash
# Откройте в браузере
open http://localhost:3000

# Или напрямую API документация
open http://localhost:8000/docs
```

## Детальная настройка

### Конфигурация PostgreSQL

Для production рекомендуется настроить:

```bash
# В kubectl (Kubernetes).yml или через environment variables
POSTGRES_MAX_CONNECTIONS=200
POSTGRES_SHARED_BUFFERS=256MB
POSTGRES_EFFECTIVE_CACHE_SIZE=1GB
```

### Конфигурация Redis

Для высокой нагрузки:

```bash
# Увеличьте maxmemory
REDIS_MAXMEMORY=2gb
REDIS_MAXMEMORY_POLICY=allkeys-lru
```

### Конфигурация RabbitMQ

```bash
# Увеличьте лимиты
RABBITMQ_VM_MEMORY_HIGH_WATERMARK=0.8
RABBITMQ_DISK_FREE_LIMIT=1GB
```

### Qdrant настройки

```bash
# Для больших коллекций
QDRANT_STORAGE_PATH=/qdrant/storage
QDRANT_HNSW_EF=128
QDRANT_HNSW_M=16
```

## Развертывание в production

### 1. SSL/TLS

```bash
# Добавьте Nginx как reverse proxy
# См. nginx.conf.example в репозитории

# Получите SSL сертификат (Let's Encrypt)
certbot --nginx -d your-domain.com
```

### 2. Secrets Management

Для production не используйте .env файл для секретов:

```bash
# Используйте Docker secrets
docker secret create anthropic_api_key ./secrets/anthropic_key.txt

# Или HashiCorp Vault
vault kv put secret/agent-system \
    anthropic_api_key="sk-ant-xxx" \
    openai_api_key="sk-xxx"
```

### 3. Backup

```bash
# PostgreSQL backup
docker exec agent-postgres pg_dump -U agent_user agent_system > backup.sql

# Qdrant backup
docker exec agent-qdrant /qdrant/qdrant --snapshot /qdrant/storage

# Restore PostgreSQL
docker exec -i agent-postgres psql -U agent_user agent_system < backup.sql
```

### 4. Мониторинг

```bash
# Настройте alerting в Prometheus
# См. monitoring/prometheus-alerts.yml

# Grafana dashboards
# Импортируйте из monitoring/grafana/dashboards/
```

### 5. Scaling

#### Horizontal scaling компонентов:

```yaml
# В kubectl (Kubernetes).yml
api-gateway:
  deploy:
    replicas: 3

orchestrator:
  deploy:
    replicas: 2
```

#### Vertical scaling:

```yaml
# Увеличьте ресурсы
postgres:
  deploy:
    resources:
      limits:
        cpus: '4'
        memory: 8G
```

## Обслуживание

### Обновление системы

```bash
# 1. Backup данных
./scripts/backup.sh

# 2. Pull новые образы
kubectl (Kubernetes) pull

# 3. Recreate containers
kubectl (Kubernetes) up -d --force-recreate

# 4. Проверка
kubectl (Kubernetes) ps
kubectl (Kubernetes) logs -f
```

### Очистка старых данных

```bash
# Подключитесь к PostgreSQL
docker exec -it agent-postgres psql -U agent_user agent_system

# Выполните cleanup запросы
DELETE FROM tasks WHERE status = 'completed' AND completed_at < NOW() - INTERVAL '30 days';
DELETE FROM metrics WHERE recorded_at < NOW() - INTERVAL '7 days';
```

### Мониторинг логов

```bash
# Все сервисы
kubectl (Kubernetes) logs -f

# Конкретный сервис
kubectl (Kubernetes) logs -f orchestrator

# С фильтрацией
kubectl (Kubernetes) logs -f | grep ERROR

# Экспорт логов
kubectl (Kubernetes) logs --no-color > logs.txt
```

## Troubleshooting

### Проблема: Сервисы не стартуют

```bash
# Проверьте логи
kubectl (Kubernetes) logs

# Проверьте ресурсы
docker stats

# Проверьте порты
netstat -an | grep LISTEN
```

### Проблема: Database connection errors

```bash
# Проверьте PostgreSQL
docker exec agent-postgres pg_isready

# Проверьте пароли в .env
cat .env | grep POSTGRES_PASSWORD

# Пересоздайте контейнер
kubectl (Kubernetes) up -d --force-recreate postgres
```

### Проблема: RabbitMQ connection refused

```bash
# Проверьте статус
docker exec agent-rabbitmq rabbitmq-diagnostics ping

# Проверьте credentials
docker exec agent-rabbitmq rabbitmqctl list_users

# Посмотрите логи
kubectl (Kubernetes) logs rabbitmq
```

### Проблема: Out of memory

```bash
# Проверьте использование памяти
docker stats

# Уменьшите количество воркеров
# В .env:
MAX_CONCURRENT_AGENTS=10

# Увеличьте swap
sudo swapon --show
```

### Проблема: Slow API responses

```bash
# Проверьте метрики в Prometheus
open http://localhost:9090

# Проверьте логи для bottlenecks
kubectl (Kubernetes) logs | grep "slow"

# Проверьте database queries
docker exec -it agent-postgres psql -U agent_user agent_system
SELECT * FROM pg_stat_activity WHERE state = 'active';
```

## Миграция на Kubernetes

Для перехода на Kubernetes:

```bash
# 1. Используйте Helm charts (см. kubernetes/ директорию)
helm install agent-system ./kubernetes/helm-chart

# 2. Или используйте kompose для конвертации
kompose convert -f kubectl (Kubernetes).yml

# 3. Apply manifests
kubectl apply -f kubernetes/
```

## Best Practices

### Безопасность

1. ✅ Всегда используйте сильные пароли
2. ✅ Регулярно обновляйте зависимости
3. ✅ Используйте secrets management
4. ✅ Настройте SSL/TLS для production
5. ✅ Ограничьте network exposure

### Производительность

1. ✅ Мониторьте метрики регулярно
2. ✅ Настройте connection pooling
3. ✅ Используйте Redis для кеширования
4. ✅ Оптимизируйте database queries
5. ✅ Настройте proper logging levels

### Reliability

1. ✅ Настройте automated backups
2. ✅ Используйте health checks
3. ✅ Настройте alerting
4. ✅ Документируйте runbooks
5. ✅ Тестируйте disaster recovery

## Полезные команды

```bash
# Перезапуск одного сервиса
kubectl (Kubernetes) restart orchestrator

# Просмотр использования ресурсов
docker stats

# Очистка Docker системы
docker system prune -a

# Export/Import образов
docker save -o images.tar $(docker images -q)
docker load -i images.tar

# Проверка health всех сервисов
kubectl (Kubernetes) ps

# Exec в контейнер
docker exec -it agent-orchestrator bash

# Копирование файлов
docker cp local_file.txt agent-orchestrator:/app/

# Просмотр networks
docker network ls
docker network inspect agent-network
```

## Support

Для вопросов и поддержки:

- 📧 Email: support@example.com
- 📝 Issues: GitHub Issues
- 💬 Slack: #ai-agents
- 📖 Docs: https://docs.example.com

---

**Версия:** 1.0  
**Последнее обновление:** 22 ноября 2024
