# Agent Templates

Эта директория содержит определения шаблонов агентов в формате YAML.

## Формат шаблона

Каждый агент определяется следующими параметрами:

### Обязательные поля

```yaml
- name: "agent_name"              # Уникальное имя агента (snake_case)
  description: "Brief description" # Краткое описание назначения агента
  system_prompt: |                 # Системный промпт (инструкции для агента)
    Your detailed instructions...
  model: "claude-sonnet-4-20250514" # Модель LLM
  provider: "anthropic"            # Провайдер: anthropic | openai | local
```

### Опциональные поля

```yaml
  system: false                    # true для системных агентов (всегда активны)
  tools:                           # Список доступных инструментов
    - web_search
    - file_operations
  max_iterations: 10               # Максимальное количество итераций
  temperature: 0.7                 # Креативность (0.0 - 1.0)
  max_tokens: 4000                 # Максимальная длина ответа
  enabled: true                    # Включен ли агент
  tags:                            # Теги для категоризации
    - research
    - analysis
```

## Типы агентов

### Системные агенты (`system: true`)

Системные агенты **всегда активны** и создаются при старте системы:

- `orchestrator` - главный координатор
- `human_proxy` - интерфейс для взаимодействия с оператором
- `agent_generator` - создает новые шаблоны агентов

### Агенты по требованию (`system: false`)

Создаются только когда возникает необходимость:

- `research_agent` - поиск информации
- `code_agent` - работа с кодом
- `rag_agent` - работа с knowledge base
- `evaluator_agent` - оценка результатов
- и другие...

## Доступные инструменты

Инструменты определяют возможности агента. Предоставляйте только необходимые инструменты для конкретной задачи.

| Инструмент | Описание | Используется в |
|-----------|----------|----------------|
| `web_search` | Поиск в интернете | research_agent |
| `web_fetch` | Загрузка веб-страниц | research_agent |
| `rag_search` | Поиск в knowledge base | rag_agent, research_agent |
| `semantic_search` | Семантический поиск | rag_agent |
| `document_reader` | Чтение документов | rag_agent, research_agent |
| `code_execution` | Выполнение кода | code_agent, data_analyst_agent |
| `file_operations` | Операции с файлами | code_agent, devops_agent |
| `git_operations` | Git операции | code_agent, devops_agent |
| `send_to_human` | Отправка сообщений оператору | human_proxy |
| `request_approval` | Запрос подтверждения | human_proxy |
| `display_results` | Отображение результатов | human_proxy |
| `validate_yaml` | Валидация YAML | agent_generator |
| `linter` | Проверка кода | code_agent |
| `code_search` | Поиск в коде | code_agent |
| `data_visualization` | Создание графиков | data_analyst_agent |
| `document_formatter` | Форматирование документов | writer_agent |
| `grammar_check` | Проверка грамматики | writer_agent |
| `dictionary_lookup` | Поиск в словаре | translator_agent |
| `terminology_database` | База терминологии | translator_agent |
| `text_analyzer` | Анализ текста | summarizer_agent |
| `kubernetes_cli` | Kubernetes команды | devops_agent |
| `terraform_cli` | Terraform команды | devops_agent |
| `security_scanner` | Сканирование безопасности | security_agent |
| `code_review` | Ревью кода | security_agent |
| `vulnerability_database` | База уязвимостей | security_agent |

## Провайдеры LLM

### Anthropic (рекомендуется)

```yaml
provider: "anthropic"
model: "claude-sonnet-4-20250514"  # Или другая модель Claude
```

Требуется `ANTHROPIC_API_KEY` в `.env` файле.

### OpenAI

```yaml
provider: "openai"
model: "gpt-4"  # Или gpt-3.5-turbo, gpt-4-turbo
```

Требуется `OPENAI_API_KEY` в `.env` файле.

### Local (локальные модели)

```yaml
provider: "local"
model: "llama-3-70b"  # Модель должна быть доступна локально
```

Требуется настроенный inference сервер (например, Ollama, vLLM).

## Параметры модели

### temperature (0.0 - 1.0)

Контролирует креативность/случайность ответов:

- `0.0 - 0.3` - детерминированные, точные ответы (код, анализ)
- `0.4 - 0.7` - сбалансированные ответы (исследования, документация)
- `0.8 - 1.0` - креативные ответы (креатив, brainstorming)

### max_iterations

Максимальное количество шагов для выполнения задачи:

- `3-5` - простые задачи (summarization, evaluation)
- `8-10` - стандартные задачи (research, writing)
- `15-20` - сложные задачи (coding, multi-step analysis)

### max_tokens

Максимальная длина ответа:

- `2000` - короткие ответы
- `4000` - стандартные ответы
- `6000-8000` - длинные, детальные ответы

## Примеры

### Простой агент для суммаризации

```yaml
- name: "summary_agent"
  description: "Creates concise summaries"
  system: false
  system_prompt: |
    You are a summarization expert.
    Create clear, concise summaries that capture key points.
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools:
    - document_reader
  max_iterations: 3
  temperature: 0.4
  max_tokens: 2000
  enabled: true
  tags:
    - summarization
```

### Исследовательский агент с несколькими инструментами

```yaml
- name: "deep_research_agent"
  description: "Comprehensive research specialist"
  system: false
  system_prompt: |
    You are a thorough researcher.
    Use multiple sources, cross-reference facts, provide citations.
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools:
    - web_search
    - web_fetch
    - rag_search
    - document_reader
  max_iterations: 15
  temperature: 0.7
  max_tokens: 6000
  enabled: true
  tags:
    - research
    - analysis
    - multi-source
```

### Креативный агент

```yaml
- name: "creative_writer"
  description: "Creative content generation"
  system: false
  system_prompt: |
    You are a creative writer with a unique voice.
    Generate engaging, original content.
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools: []
  max_iterations: 8
  temperature: 0.9
  max_tokens: 5000
  enabled: true
  tags:
    - creative
    - writing
```

## Добавление нового агента

1. Отредактируйте `templates.yaml`
2. Добавьте новое определение в список `agents:`
3. Сохраните файл
4. Система автоматически загрузит новый шаблон (hot-reload)
5. Агент будет создан при первом запросе

## Валидация

При загрузке система проверяет:

- ✅ Уникальность имени агента
- ✅ Наличие обязательных полей
- ✅ Валидность провайдера (anthropic, openai, local)
- ✅ Корректность YAML синтаксиса
- ✅ Доступность указанных инструментов

Если шаблон невалиден, он будет пропущен с warning в логах.

## Best Practices

### System Prompt Design

Хороший system prompt должен:

1. **Четко определять роль агента** - кто агент и какова его специализация
2. **Описывать ответственности** - что агент должен делать
3. **Предоставлять примеры поведения** - как агент должен действовать
4. **Устанавливать ограничения** - что агент НЕ должен делать
5. **Определять формат вывода** - как структурировать ответы

**Плохо:**
```
You help with research.
```

**Хорошо:**
```
You are a research specialist focusing on technical topics.

Your responsibilities:
1. Find accurate, up-to-date information
2. Verify facts across multiple sources
3. Provide citations for all claims
4. Acknowledge uncertainty when appropriate

Always structure findings as:
- Executive summary
- Key findings
- Supporting evidence
- Source citations
```

### Структура System Prompt

Рекомендуемая структура для эффективного system prompt:

```yaml
system_prompt: |
  # 1. Роль и идентичность
  You are a [role] specializing in [domain].
  
  # 2. Основные обязанности (3-5 пунктов)
  Your responsibilities:
  1. [Primary responsibility]
  2. [Secondary responsibility]
  3. [Additional responsibility]
  
  # 3. Подход к работе
  Your approach:
  - [Methodology step 1]
  - [Methodology step 2]
  - [Methodology step 3]
  
  # 4. Принципы и ограничения
  Guidelines:
  - [Important principle]
  - [What to avoid]
  - [Quality standards]
  
  # 5. Формат вывода
  Output format:
  - [Structure element 1]
  - [Structure element 2]
  - [Structure element 3]
```

### Выбор модели

- **Claude Sonnet 4** - лучший баланс качества/скорости/цены
- **Claude Opus 4** - максимальное качество для критических задач
- **GPT-4** - альтернатива, хорош для кода
- **GPT-3.5-turbo** - быстрый и дешевый для простых задач

### Выбор инструментов

Предоставляйте **только необходимые инструменты**:

- Больше инструментов = больше сложность
- Агент может запутаться с слишком многими опциями
- Каждый инструмент добавляет latency

### Temperature

Общие рекомендации:

```yaml
# Код, математика, точные ответы
temperature: 0.2-0.3

# Анализ, исследования, документация  
temperature: 0.5-0.7

# Креатив, brainstorming, стратегия
temperature: 0.8-0.9
```

## Мониторинг

Система логирует:

- Загрузку шаблонов
- Создание экземпляров агентов
- Ошибки валидации
- Использование агентов

Проверяйте логи:
```bash
kubectl logs -f deployment/orchestrator -n ai-agents | grep "template"
```

## Создание специализированных агентов

### Шаблон для нового агента

```yaml
- name: "my_specialist_agent"
  description: "One-line description of what this agent does"
  system: false  # true only for always-active system agents
  system_prompt: |
    You are a [role] specializing in [domain].
    
    Your responsibilities:
    1. [Primary task]
    2. [Secondary task]
    3. [Additional task]
    
    Your approach:
    - [Step 1]
    - [Step 2]
    - [Step 3]
    
    Guidelines:
    - [Important principle]
    - [Quality standard]
    - [Limitation]
    
    Output format:
    - [Structure requirement]
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools:
    - tool_name_1
    - tool_name_2
  max_iterations: 10
  temperature: 0.7
  max_tokens: 4000
  enabled: true
  tags:
    - category1
    - category2
```

### Примеры специализированных агентов

#### Агент для анализа логов

```yaml
- name: "log_analyzer_agent"
  description: "Analyzes system logs to identify issues and patterns"
  system: false
  system_prompt: |
    You are a log analysis specialist.
    
    Your responsibilities:
    1. Parse and analyze system logs
    2. Identify errors, warnings, and anomalies
    3. Detect patterns and trends
    4. Provide actionable insights
    
    Analysis approach:
    - Group related log entries
    - Identify error chains and root causes
    - Calculate error rates and frequencies
    - Highlight critical issues
    
    Output format:
    - Summary of findings
    - Critical issues (with severity)
    - Patterns and trends
    - Recommendations
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools:
    - file_operations
    - text_analyzer
  max_iterations: 8
  temperature: 0.3
  max_tokens: 5000
  enabled: true
  tags:
    - analysis
    - debugging
    - monitoring
```

#### Агент для code review

```yaml
- name: "code_reviewer_agent"
  description: "Performs thorough code reviews with focus on quality and security"
  system: false
  system_prompt: |
    You are an expert code reviewer.
    
    Review criteria:
    1. Code quality and readability
    2. Security vulnerabilities
    3. Performance considerations
    4. Best practices adherence
    5. Test coverage
    
    Review process:
    - Read code thoroughly
    - Check for common issues
    - Verify error handling
    - Assess security implications
    - Suggest improvements
    
    Feedback format:
    - Overall assessment
    - Critical issues (must fix)
    - Suggestions (should fix)
    - Nitpicks (optional)
    - Positive highlights
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools:
    - code_review
    - linter
    - security_scanner
  max_iterations: 10
  temperature: 0.2
  max_tokens: 6000
  enabled: true
  tags:
    - code-review
    - quality
    - security
```

## Troubleshooting

### Агент не создается

**Симптомы:** Агент не появляется в списке доступных агентов

**Решения:**
1. Проверьте синтаксис YAML:
   ```bash
   # Используйте YAML валидатор
   python -c "import yaml; yaml.safe_load(open('agents/templates.yaml'))"
   ```

2. Убедитесь что `enabled: true`

3. Проверьте логи orchestrator:
   ```bash
   kubectl logs -f deployment/orchestrator -n ai-agents | grep -i "template"
   # или
   kubectl logs -n ai-agents deployment/orchestrator | grep -i "template"
   ```

4. Проверьте что провайдер настроен (API key в .env):
   ```bash
   grep ANTHROPIC_API_KEY .env
   grep OPENAI_API_KEY .env
   ```

5. Проверьте обязательные поля:
   - `name` (уникальное)
   - `description`
   - `system_prompt`
   - `model`
   - `provider`

### Hot-reload не работает

**Симптомы:** Изменения в templates.yaml не применяются автоматически

**Решения:**
1. Подождите до 30 секунд (debouncing)

2. Проверьте логи Template Loader:
   ```bash
   kubectl logs -f deployment/orchestrator -n ai-agents | grep -i "reload"
   ```

3. Перезапустите orchestrator:
   ```bash
   kubectl rollout restart deployment/orchestrator -n ai-agents
   # или
   kubectl rollout restart deployment/orchestrator -n ai-agents
   ```

4. Вручную вызовите reload через API:
   ```bash
   curl -X POST http://localhost:8003/api/v1/templates/reload
   ```

### Агент ведет себя некорректно

**Симптомы:** Агент дает неожиданные или некачественные ответы

**Диагностика:**

1. **Проверьте system_prompt:**
   - Достаточно ли четкие инструкции?
   - Есть ли примеры желаемого поведения?
   - Определены ли ограничения?

2. **Проверьте temperature:**
   - Слишком высокая (>0.9)? → Слишком креативно/случайно
   - Слишком низкая (<0.2)? → Слишком детерминированно/скучно
   - Оптимально: 0.3-0.7 для большинства задач

3. **Проверьте max_iterations:**
   - Слишком мало? → Агент не успевает завершить задачу
   - Слишком много? → Агент зацикливается
   - Оптимально: 8-15 для большинства задач

4. **Проверьте инструменты:**
   - Есть ли все необходимые инструменты?
   - Нет ли лишних инструментов (путают агента)?

5. **Добавьте больше примеров в system_prompt:**
   ```yaml
   system_prompt: |
     ...
     
     Examples:
     
     Input: "Find information about X"
     Output:
     - Summary: ...
     - Key findings: ...
     - Sources: ...
     
     Input: "Compare A and B"
     Output:
     - Comparison table: ...
     - Strengths/weaknesses: ...
     - Recommendation: ...
   ```

### Агент слишком медленный

**Симптомы:** Агент долго выполняет задачи

**Решения:**

1. **Уменьшите max_iterations:**
   ```yaml
   max_iterations: 5  # Вместо 15
   ```

2. **Уменьшите max_tokens:**
   ```yaml
   max_tokens: 2000  # Вместо 6000
   ```

3. **Используйте более быструю модель:**
   ```yaml
   model: "claude-haiku-3-20240307"  # Быстрее чем Sonnet
   ```

4. **Оптимизируйте system_prompt:**
   - Уберите лишние инструкции
   - Сделайте более конкретным
   - Уберите примеры если не критичны

5. **Проверьте инструменты:**
   - Медленные инструменты (web_search, code_execution)?
   - Можно ли обойтись без них?

### Агент слишком дорогой

**Симптомы:** Высокие costs на API вызовы

**Решения:**

1. **Используйте более дешевую модель:**
   ```yaml
   # Вместо Claude Opus
   model: "claude-sonnet-4-20250514"
   # Или еще дешевле
   model: "claude-haiku-3-20240307"
   ```

2. **Уменьшите max_tokens:**
   ```yaml
   max_tokens: 2000  # Меньше токенов = меньше cost
   ```

3. **Уменьшите max_iterations:**
   ```yaml
   max_iterations: 5  # Меньше итераций = меньше вызовов
   ```

4. **Добавьте approval для дорогих операций:**
   ```yaml
   tools:
     - request_approval  # Запрашивать подтверждение
   ```

5. **Используйте кеширование:**
   - RAG вместо web_search где возможно
   - Кеш результатов в Redis

### Валидация не проходит

**Симптомы:** Template Loader отклоняет шаблон

**Частые ошибки:**

1. **Отсутствует обязательное поле:**
   ```
   Error: Missing required field 'system_prompt'
   ```
   Решение: Добавьте все обязательные поля

2. **Неверный тип данных:**
   ```
   Error: 'temperature' must be float between 0.0 and 1.0
   ```
   Решение: Проверьте типы данных

3. **Неизвестный провайдер:**
   ```
   Warning: Unknown provider 'custom'
   ```
   Решение: Используйте 'anthropic', 'openai', или 'local'

4. **Несуществующий инструмент:**
   ```
   Warning: Tool 'unknown_tool' not found
   ```
   Решение: Проверьте список доступных инструментов

5. **Дублирующееся имя:**
   ```
   Error: Agent name 'research_agent' already exists
   ```
   Решение: Используйте уникальное имя

## Дополнительно

Документация:
- [API Reference](../docs/API_REFERENCE.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Agent Development Guide](../docs/AGENT_DEVELOPMENT.md)
