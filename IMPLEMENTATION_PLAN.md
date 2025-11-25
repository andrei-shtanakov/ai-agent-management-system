# 🎯 План реализации параллельной работы агентов с RAG

## ✅ Что уже готово:

```
✅ Kubernetes кластер (Kind)
✅ Redis + PostgreSQL (стабильно работают)
✅ Orchestrator (healthy, использует Redis Streams)
✅ Agent Pools готовы:
   - research-agent-pool (2 replicas) → для поиска информации
   - evaluator-agent-pool (1 replica) → для анализа
   - rag-agent-pool (1 replica) → для работы с RAG
   - code-agent-pool (1 replica) → для генерации кода
✅ API Gateway, Human Proxy, Web UI
✅ Автомасштабирование (HPA) манифесты готовы
```

## ⚠️ Что нужно исправить:

```
❌ Agent pools в CrashLoopBackOff (пытаются подключиться к RabbitMQ)
❌ Qdrant удален (нужен для RAG)
❌ Нужно обновить agent runtime для использования Redis
```

---

## 🚀 ПЛАН ДЕЙСТВИЙ

### ЭТАП 1: Добавить легковесный Qdrant (15 минут)

**Цель:** Вернуть RAG функциональность с минимальными ресурсами (200 MB)

```bash
# 1. Создать оптимизированный Qdrant манифест
cat > k8s/databases/qdrant-lightweight.yaml << 'EOF'
apiVersion: v1
kind: Service
metadata:
  name: qdrant
  namespace: ai-agents
spec:
  ports:
  - port: 6333
    targetPort: 6333
    name: http
  - port: 6334
    targetPort: 6334
    name: grpc
  selector:
    app: qdrant
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: qdrant
  namespace: ai-agents
  labels:
    app: qdrant
    component: database
spec:
  serviceName: qdrant
  replicas: 1
  selector:
    matchLabels:
      app: qdrant
  template:
    metadata:
      labels:
        app: qdrant
        component: database
    spec:
      containers:
      - name: qdrant
        image: qdrant/qdrant:latest
        ports:
        - containerPort: 6333
          name: http
        - containerPort: 6334
          name: grpc
        env:
        # Оптимизация для минимального потребления памяти
        - name: QDRANT__STORAGE__OPTIMIZERS__MEMMAP_THRESHOLD
          value: "5000"
        - name: QDRANT__STORAGE__OPTIMIZERS__INDEXING_THRESHOLD
          value: "10000"
        - name: QDRANT__SERVICE__MAX_REQUEST_SIZE_MB
          value: "32"
        - name: QDRANT__STORAGE__WAL__WAL_CAPACITY_MB
          value: "32"
        - name: QDRANT__STORAGE__PERFORMANCE__MAX_SEARCH_THREADS
          value: "2"
        resources:
          requests:
            cpu: 100m
            memory: 200Mi  # Минимум для работы
          limits:
            cpu: 500m
            memory: 400Mi  # Максимум
        volumeMounts:
        - name: qdrant-storage
          mountPath: /qdrant/storage
        readinessProbe:
          httpGet:
            path: /
            port: 6333
          initialDelaySeconds: 10
          periodSeconds: 5
        livenessProbe:
          httpGet:
            path: /
            port: 6333
          initialDelaySeconds: 30
          periodSeconds: 10
  volumeClaimTemplates:
  - metadata:
      name: qdrant-storage
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 2Gi
EOF

# 2. Применить
kubectl apply -f k8s/databases/qdrant-lightweight.yaml

# 3. Дождаться готовности
kubectl wait --for=condition=ready pod -l app=qdrant -n ai-agents --timeout=120s

# 4. Проверить
kubectl logs -f statefulset/qdrant -n ai-agents
```

**Результат:** Qdrant работает с потреблением 200-300 MB вместо 512 MB

---

### ЭТАП 2: Исправить Agent Pools для Redis (20 минут)

**Проблема:** Agent pools пытаются подключиться к RabbitMQ

**Решение:** Обновить agent_runtime для использования Redis Streams

```bash
# 1. Проверить текущий Dockerfile agent runtime
cat agent_runtime/Dockerfile
```

**Если agent_runtime еще не создан**, следуем инструкциям из CLAUDE.md:

```bash
# Создать agent_runtime/main.py с поддержкой Redis
# (см. CLAUDE.md ЭТАП 1)

# Или просто обновить agent pool deployments для использования Redis
kubectl set env deployment/research-agent-pool \
  MESSAGE_BROKER_TYPE=redis \
  REDIS_HOST=redis \
  REDIS_PORT=6379 \
  -n ai-agents

kubectl set env deployment/evaluator-agent-pool \
  MESSAGE_BROKER_TYPE=redis \
  REDIS_HOST=redis \
  REDIS_PORT=6379 \
  -n ai-agents

kubectl set env deployment/rag-agent-pool \
  MESSAGE_BROKER_TYPE=redis \
  REDIS_HOST=redis \
  REDIS_PORT=6379 \
  QDRANT_HOST=qdrant \
  QDRANT_PORT=6333 \
  -n ai-agents
```

---

### ЭТАП 3: Создать workflow для параллельной работы (30 минут)

**Цель:** Реализовать сценарий из вашего use case

```python
# src/orchestrator/workflows/parallel_research_workflow.py

"""
Workflow для параллельной работы агентов:
1. Несколько research агентов ищут информацию
2. Сохраняют в RAG
3. Несколько evaluator агентов анализируют
4. Orchestrator выбирает лучшее заключение
"""

import asyncio
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class ParallelResearchWorkflow:
    """
    Workflow для демонстрации параллельной работы агентов
    """

    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    async def execute(self, research_query: str, num_research_agents: int = 3,
                     num_evaluator_agents: int = 3) -> Dict:
        """
        Выполнить полный цикл:
        1. Параллельный поиск информации
        2. Сохранение в RAG
        3. Параллельный анализ
        4. Выбор лучшего заключения

        Args:
            research_query: Тема для исследования
            num_research_agents: Количество агентов для поиска
            num_evaluator_agents: Количество агентов для анализа

        Returns:
            Dict с результатами и метриками
        """

        logger.info(f"Starting parallel research workflow: {research_query}")
        workflow_start = asyncio.get_event_loop().time()

        # ЭТАП 1: Параллельный поиск
        logger.info(f"Stage 1: Research ({num_research_agents} agents)")
        research_results = await self._parallel_research(
            research_query,
            num_research_agents
        )

        # ЭТАП 2: Сохранение в RAG
        logger.info("Stage 2: Saving to RAG")
        rag_docs = await self._save_to_rag(research_results)

        # ЭТАП 3: Параллельный анализ
        logger.info(f"Stage 3: Analysis ({num_evaluator_agents} agents)")
        analysis_results = await self._parallel_analysis(
            research_query,
            num_evaluator_agents
        )

        # ЭТАП 4: Выбор лучшего
        logger.info("Stage 4: Selecting best conclusion")
        best_conclusion = await self._select_best(analysis_results)

        workflow_duration = asyncio.get_event_loop().time() - workflow_start

        result = {
            "workflow": "parallel_research",
            "query": research_query,
            "stages": {
                "research": {
                    "num_agents": num_research_agents,
                    "results": research_results
                },
                "rag": {
                    "documents_saved": len(rag_docs)
                },
                "analysis": {
                    "num_agents": num_evaluator_agents,
                    "results": analysis_results
                },
                "conclusion": best_conclusion
            },
            "metrics": {
                "total_duration": workflow_duration,
                "total_agents_used": num_research_agents + num_evaluator_agents
            }
        }

        logger.info(f"Workflow completed in {workflow_duration:.2f}s")

        return result

    async def _parallel_research(self, query: str, num_agents: int) -> List[Dict]:
        """Параллельный поиск информации"""

        # Создаем задачи для каждого агента
        tasks = []
        for i in range(num_agents):
            task_id = f"research_{i}_{asyncio.get_event_loop().time()}"

            task = self.orchestrator.execute_task(
                task_id=task_id,
                agent_type="research",
                input_data={
                    "query": query,
                    "focus_area": f"aspect_{i+1}",  # Каждый агент ищет свой аспект
                    "save_to_rag": True
                }
            )
            tasks.append(task)

        # Выполняем все параллельно
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Фильтруем успешные результаты
        successful = [
            r for r in results
            if not isinstance(r, Exception)
        ]

        logger.info(f"Research completed: {len(successful)}/{num_agents} succeeded")

        return successful

    async def _save_to_rag(self, research_results: List[Dict]) -> List[str]:
        """Сохранить результаты исследования в RAG"""

        # Отправляем задачу RAG агенту для сохранения
        rag_docs = []

        for result in research_results:
            doc_id = await self.orchestrator.execute_task(
                task_id=f"rag_save_{len(rag_docs)}",
                agent_type="rag",
                input_data={
                    "action": "save",
                    "content": result.get("result", {}).get("answer", ""),
                    "metadata": {
                        "source": "research",
                        "task_id": result.get("task_id")
                    }
                }
            )
            rag_docs.append(doc_id)

        logger.info(f"Saved {len(rag_docs)} documents to RAG")

        return rag_docs

    async def _parallel_analysis(self, query: str, num_agents: int) -> List[Dict]:
        """Параллельный анализ с использованием RAG"""

        tasks = []
        for i in range(num_agents):
            task_id = f"analysis_{i}_{asyncio.get_event_loop().time()}"

            task = self.orchestrator.execute_task(
                task_id=task_id,
                agent_type="evaluator",
                input_data={
                    "query": query,
                    "use_rag": True,  # Использовать контекст из RAG
                    "perspective": f"perspective_{i+1}"  # Разные точки зрения
                }
            )
            tasks.append(task)

        # Выполняем параллельно
        results = await asyncio.gather(*tasks, return_exceptions=True)

        successful = [
            r for r in results
            if not isinstance(r, Exception)
        ]

        logger.info(f"Analysis completed: {len(successful)}/{num_agents} succeeded")

        return successful

    async def _select_best(self, analysis_results: List[Dict]) -> Dict:
        """Выбрать лучшее заключение среди всех анализов"""

        # Простой scoring based на длине и качестве
        scored = []
        for result in analysis_results:
            answer = result.get("result", {}).get("answer", "")

            # Простая метрика качества
            score = len(answer.split())  # Количество слов

            scored.append({
                "task_id": result.get("task_id"),
                "answer": answer,
                "score": score
            })

        # Сортируем по score
        scored.sort(key=lambda x: x["score"], reverse=True)

        best = scored[0] if scored else None

        logger.info(f"Best conclusion selected: task_id={best.get('task_id')}, score={best.get('score')}")

        return {
            "best": best,
            "all_scores": [{"task_id": s["task_id"], "score": s["score"]} for s in scored]
        }


# Добавить endpoint в orchestrator service.py
@app.post("/workflows/parallel-research")
async def execute_parallel_research(
    query: str,
    num_research_agents: int = 3,
    num_evaluator_agents: int = 3
):
    """
    Выполнить workflow параллельного исследования
    """
    workflow = ParallelResearchWorkflow(orchestrator)
    result = await workflow.execute(
        research_query=query,
        num_research_agents=num_research_agents,
        num_evaluator_agents=num_evaluator_agents
    )
    return result
```

---

### ЭТАП 4: Настроить автомасштабирование (10 минут)

**Цель:** Показать как система адаптируется к нагрузке

```yaml
# k8s/hpa/agent-pools-hpa.yaml

# Research agent pool HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: research-agent-pool-hpa
  namespace: ai-agents
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: research-agent-pool
  minReplicas: 2
  maxReplicas: 8  # До 8 агентов при высокой нагрузке
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
---
# Evaluator agent pool HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: evaluator-agent-pool-hpa
  namespace: ai-agents
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: evaluator-agent-pool
  minReplicas: 2
  maxReplicas: 6
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

```bash
# Применить HPA
kubectl apply -f k8s/hpa/agent-pools-hpa.yaml

# Проверить
kubectl get hpa -n ai-agents -w
```

---

### ЭТАП 5: Тестирование (15 минут)

```bash
# 1. Проверить что все компоненты Ready
kubectl get pods -n ai-agents

# Должно быть:
# ✅ redis-0: Running
# ✅ postgres-0: Running
# ✅ qdrant-0: Running
# ✅ orchestrator-xxx: Running
# ✅ research-agent-pool-xxx: Running (2+ pods)
# ✅ evaluator-agent-pool-xxx: Running (2+ pods)

# 2. Тестовый workflow
kubectl port-forward svc/orchestrator 8000:8000 -n ai-agents &

curl -X POST http://localhost:8000/workflows/parallel-research \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the latest trends in AI agents in 2025?",
    "num_research_agents": 3,
    "num_evaluator_agents": 3
  }'

# 3. Проверить логи агентов
kubectl logs -f deployment/research-agent-pool -n ai-agents
kubectl logs -f deployment/evaluator-agent-pool -n ai-agents

# 4. Проверить автомасштабирование
kubectl get hpa -n ai-agents -w

# 5. Нагрузить систему (посмотреть как HPA добавляет агентов)
for i in {1..10}; do
  curl -X POST http://localhost:8000/workflows/parallel-research \
    -H "Content-Type: application/json" \
    -d "{\"query\": \"Research topic ${i}\", \"num_research_agents\": 5, \"num_evaluator_agents\": 5}" &
done

# Наблюдать как увеличивается количество pod'ов
watch kubectl get pods -n ai-agents
```

---

## 📊 Ожидаемый результат

### После всех этапов:

```
✅ Kubernetes кластер: Stable
✅ Qdrant: Running (200 MB)
✅ Redis + PostgreSQL: Running
✅ Orchestrator: Healthy
✅ Research agents: 2-8 pods (auto-scaling)
✅ Evaluator agents: 2-6 pods (auto-scaling)
✅ Parallel workflow: Working

📈 Демонстрация:
- Параллельная работа 3-5 research агентов
- Сохранение в RAG (Qdrant)
- Параллельный анализ 3-5 evaluator агентов
- Выбор лучшего заключения
- Автомасштабирование при нагрузке

💾 Ресурсы:
TOTAL: ~2.1 GB (укладывается в Mac)
```

---

## 🎯 Почему Kubernetes лучше для вашей цели:

| Аспект | Kubernetes | podman-compose |
|--------|-----------|----------------|
| **Параллельная работа** | ✅ Agent pools из коробки | ❌ Нужно вручную |
| **Автомасштабирование** | ✅ HPA | ❌ Нет |
| **Надежность** | ✅ Auto-restart | ❌ Manual restart |
| **Демонстрация** | ✅ Production-ready | ⚠️ Локальный dev |
| **Гибкость** | ✅ Scale 1-100+ | ❌ Фиксированное количество |
| **Распределение** | ✅ Orchestrator | ❌ Нужен свой балансер |

---

## ⏱️ Общее время: ~90 минут

1. Qdrant: 15 мин
2. Agent Pools: 20 мин
3. Workflow: 30 мин
4. HPA: 10 мин
5. Тестирование: 15 мин

**Готов помочь с реализацией любого этапа! С чего начнем?** 🚀

Рекомендую начать с **ЭТАПА 1** (добавить легковесный Qdrant), затем **ЭТАП 2** (исправить agent pools).
