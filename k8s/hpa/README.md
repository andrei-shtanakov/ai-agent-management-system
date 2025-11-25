# Horizontal Pod Autoscaling (HPA) для Agent Pools

## Обзор

HPA автоматически масштабирует количество pod'ов в agent pools на основе использования CPU.

## Настройки HPA

Для каждого agent pool (research, code, rag, evaluator):

### Параметры масштабирования:
- **Min replicas**: 1 pod
- **Max replicas**: 5 pods
- **Target CPU**: 50% utilization
- **Метрики**: CPU

### Поведение Scale Up (увеличение):
- **Stabilization**: 0 секунд (немедленное масштабирование)
- **Политики**:
  - Увеличение на 100% каждые 15 секунд
  - Добавление 2 pod'ов каждые 15 секунд
  - Выбирается максимальное значение

### Поведение Scale Down (уменьшение):
- **Stabilization**: 60 секунд
- **Политика**: Уменьшение на 50% каждые 60 секунд

## Мониторинг HPA

### Проверить статус всех HPA:
```bash
kubectl get hpa -n ai-agents
```

### Детальная информация о HPA:
```bash
kubectl describe hpa research-agent-pool-hpa -n ai-agents
```

### Наблюдать за изменениями в реальном времени:
```bash
kubectl get hpa -n ai-agents --watch
```

### Проверить метрики pod'ов:
```bash
kubectl top pods -n ai-agents -l component=agent
```

## Тестирование автомасштабирования

Запустите тестовый скрипт:
```bash
./scripts/test-autoscaling.sh
```

Скрипт:
1. Показывает начальное состояние HPA
2. Генерирует нагрузку через 20 параллельных workflow запросов
3. Отслеживает изменения в HPA
4. Показывает финальное состояние после масштабирования

## Ручное управление

### Временно отключить HPA:
```bash
kubectl delete hpa research-agent-pool-hpa -n ai-agents
```

### Ручное масштабирование (когда HPA отключен):
```bash
kubectl scale deployment research-agent-pool --replicas=3 -n ai-agents
```

### Восстановить HPA:
```bash
kubectl apply -f k8s/hpa/agent-pools-hpa.yaml
```

## Требования

HPA требует:
1. **Metrics Server**: Должен быть установлен и работать
   ```bash
   kubectl get deployment metrics-server -n kube-system
   ```

2. **Resource Requests**: Deployments должны иметь CPU requests
   ```bash
   kubectl get deployment research-agent-pool -n ai-agents -o yaml | grep -A 2 "requests:"
   ```

## Примеры сценариев

### Сценарий 1: Внезапный всплеск нагрузки
- Поступает 10 одновременных workflow запросов
- CPU агентов увеличивается до 80%
- HPA немедленно добавляет 2 новых pod'а
- Через 15 секунд добавляет еще 2 pod'а если нагрузка сохраняется

### Сценарий 2: Постепенное снижение нагрузки
- Запросы прекращаются
- CPU падает до 10%
- HPA ждет 60 секунд для стабилизации
- Уменьшает количество pod'ов на 50%
- Через минуту снова проверяет и уменьшает еще на 50%
- Не уменьшает ниже minReplicas (1 pod)

## Troubleshooting

### HPA показывает "unknown" targets:
```bash
# Проверить что metrics-server работает
kubectl get apiservice v1beta1.metrics.k8s.io

# Проверить логи metrics-server
kubectl logs -n kube-system deployment/metrics-server
```

### Pod'ы не масштабируются:
```bash
# Проверить что deployment имеет resource requests
kubectl describe deployment research-agent-pool -n ai-agents | grep -A 5 "Requests:"

# Проверить события HPA
kubectl describe hpa research-agent-pool-hpa -n ai-agents | tail -20
```

### Слишком агрессивное масштабирование:
Отредактируйте `behavior` секцию в HPA:
```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 30  # Увеличьте для менее агрессивного scaling
```

## Метрики и мониторинг

Для production рекомендуется:
1. Настроить Prometheus для сбора метрик HPA
2. Создать Grafana dashboard для визуализации
3. Настроить алерты на аномальное поведение HPA

Пример метрик для мониторинга:
- `kube_horizontalpodautoscaler_status_current_replicas`
- `kube_horizontalpodautoscaler_status_desired_replicas`
- `kube_horizontalpodautoscaler_spec_max_replicas`
- `kube_horizontalpodautoscaler_spec_min_replicas`
