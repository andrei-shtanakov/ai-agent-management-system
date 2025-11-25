# 🚀 Быстрый старт - AI Agent Management System

## Проверка состояния

```bash
# Все компоненты системы
kubectl get all -n ai-agents

# Статус HPA
kubectl get hpa -n ai-agents

# Метрики
kubectl top pods -n ai-agents
```

## Использование Parallel Research Workflow

### 1. Port-forward к Orchestrator

```bash
kubectl port-forward svc/orchestrator 8000:8000 -n ai-agents
```

### 2. Запустить workflow

```bash
curl -X POST "http://localhost:8000/workflows/parallel-research?query=What%20is%20Kubernetes&num_research_agents=3&num_evaluator_agents=3"
```

**Параметры:**
- `query` - вопрос для исследования
- `num_research_agents` - количество research агентов (1-5)
- `num_evaluator_agents` - количество evaluator агентов (1-5)

**Пример ответа:**
```json
{
  "workflow": "parallel_research",
  "query": "What is Kubernetes",
  "stages": {
    "research": {
      "num_agents": 3,
      "successful": 3,
      "duration_seconds": 15.2,
      "results": [...]
    },
    "rag": {
      "documents_saved": 3,
      "duration_seconds": 0.5
    },
    "analysis": {
      "num_agents": 3,
      "successful": 3,
      "duration_seconds": 12.8,
      "results": [...]
    },
    "conclusion": {
      "best": {...},
      "reason": "Highest score: 245.5"
    }
  },
  "metrics": {
    "total_duration_seconds": 28.5,
    "total_agents_used": 6,
    "average_agent_time": 4.75
  }
}
```

## Тестирование автомасштабирования

```bash
# Запустить нагрузочный тест
./scripts/test-autoscaling.sh

# Наблюдать за HPA в реальном времени
kubectl get hpa -n ai-agents --watch
```

**Что произойдет:**
1. Скрипт отправит 20 параллельных workflow запросов
2. CPU агентов увеличится
3. HPA добавит новые pod'ы (до 5 на каждый тип)
4. После завершения нагрузки pod'ы постепенно уменьшатся

## Проверка health endpoints

```bash
# Orchestrator
kubectl exec -n ai-agents deployment/orchestrator -- curl -s http://localhost:8000/health

# Research Agent Pool
kubectl exec -n ai-agents deployment/research-agent-pool -- curl -s http://localhost:8000/health

# Code Agent Pool
kubectl exec -n ai-agents deployment/code-agent-pool -- curl -s http://localhost:8000/health
```

## Просмотр логов

```bash
# Orchestrator
kubectl logs -n ai-agents deployment/orchestrator --tail=50

# Research agents
kubectl logs -n ai-agents deployment/research-agent-pool --tail=50

# Все agent pools
kubectl logs -n ai-agents -l component=agent --tail=20
```

## Управление API ключами

```bash
# Интерактивная установка ключей
./scripts/set-api-keys.sh

# Проверить что ключи установлены
kubectl get secret llm-api-keys -n ai-agents
```

## Масштабирование вручную

```bash
# Отключить HPA (временно)
kubectl delete hpa research-agent-pool-hpa -n ai-agents

# Масштабировать вручную
kubectl scale deployment research-agent-pool --replicas=3 -n ai-agents

# Восстановить HPA
kubectl apply -f k8s/hpa/agent-pools-hpa.yaml
```

## Мониторинг ресурсов

```bash
# Использование по nodes
kubectl top nodes

# Top pods по CPU
kubectl top pods -n ai-agents --sort-by=cpu

# Top pods по Memory
kubectl top pods -n ai-agents --sort-by=memory
```

## Комплексное тестирование

```bash
# Запустить все тесты
./scripts/test-system.sh
```

Тесты проверяют:
- ✅ Pod health
- ✅ Service availability
- ✅ HPA configuration
- ✅ Database health
- ✅ Metrics server
- ✅ API endpoints
- ✅ Agent connectivity

## Troubleshooting

### Проблема: HPA показывает "unknown" targets

```bash
# Проверить metrics-server
kubectl get deployment metrics-server -n kube-system
kubectl logs -n kube-system deployment/metrics-server

# Перезапустить metrics-server
kubectl rollout restart deployment/metrics-server -n kube-system
```

### Проблема: Agent pool CrashLoopBackOff

```bash
# Проверить логи
kubectl logs -n ai-agents deployment/research-agent-pool

# Проверить API ключи
kubectl get secret llm-api-keys -n ai-agents -o jsonpath='{.data.anthropic-key}' | base64 -d
```

### Проблема: Workflow возвращает пустые результаты

```bash
# Проверить что agent pool services существуют
kubectl get svc -n ai-agents | grep agent-pool

# Проверить connectivity
kubectl exec -n ai-agents deployment/orchestrator -- curl http://research-agent-pool:8000/health
```

## Полезные команды

```bash
# Рестарт всех agent pools
kubectl rollout restart deployment -l component=agent -n ai-agents

# Рестарт orchestrator
kubectl rollout restart deployment/orchestrator -n ai-agents

# Удалить все HPA
kubectl delete hpa --all -n ai-agents

# Пересоздать все agent pool services
kubectl delete svc -l component=agent -n ai-agents
kubectl apply -f k8s/services/agent-pools.yaml
```

## Документация

- `FINAL_REPORT.md` - полный отчет о проекте
- `IMPLEMENTATION_PLAN.md` - план реализации
- `k8s/hpa/README.md` - документация HPA
- `docs/ARCHITECTURE.md` - архитектура системы

---

**Система готова к использованию!** 🎉

Для вопросов и проблем:
- Проверить `FINAL_REPORT.md`
- Запустить `./scripts/test-system.sh`
- Просмотреть логи компонентов
