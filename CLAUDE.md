# 🤖 CLAUDE.md - Пошаговая реализация недостающих компонентов

**Дата создания:** 22 ноября 2025  
**Для:** Claude AI Assistant или разработчика  
**Цель:** Завершить реализацию AI Agent Management System для Minikube

---

## 📋 Общий статус проекта

### ✅ Что уже готово (85%):

- [x] Полная документация (8 файлов)
- [x] Kubernetes манифесты (StatefulSets, Deployments, HPA)
- [x] Шаблоны 13 агентов (agents/templates.yaml)
- [x] API Gateway сервис
- [x] Human Proxy сервис с WebSocket
- [x] Web UI (HTML/CSS/JS)
- [x] Docker Compose конфигурация (опционально)
- [x] Базовая архитектура Orchestrator

### ⚠️ Что нужно создать (15%):

- [ ] **Agent Runtime** (приоритет 1) - 40% оставшейся работы
- [ ] **Orchestrator для Kubernetes** (приоритет 2) - 30%
- [ ] **RAG Service полная реализация** (приоритет 3) - 15%
- [ ] **Embedding Service** (приоритет 4) - 10%
- [ ] **Kubernetes Services манифесты** (приоритет 5) - 5%

---

## 🎯 ЭТАП 1: Agent Runtime (3-4 часа)

### Описание
Agent Runtime - это универсальный контейнер, который может работать как любой тип агента (research, code, RAG и т.д.) в зависимости от переменной окружения `AGENT_TEMPLATE`.

### Структура директории

```bash
mkdir -p agent_runtime
cd agent_runtime
```

Создать файлы:
```
agent_runtime/
├── main.py              # FastAPI приложение
├── agent_factory.py     # Фабрика агентов
├── agent_base.py        # Базовый класс агента
├── tools/               # Инструменты для агентов
│   ├── __init__.py
│   ├── web_search.py
│   ├── code_execution.py
│   └── rag_tools.py
├── Dockerfile
└── requirements.txt
```

---

### Шаг 1.1: Создать requirements.txt

```bash
# /Users/Andrei_Shtanakov/ai-agent-management-system/agent_runtime/requirements.txt
```

```txt
# FastAPI и ASGI сервер
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0

# LLM клиенты
anthropic==0.7.7
openai==1.3.7

# Утилиты
httpx==0.25.1
pyyaml==6.0.1
python-dotenv==1.0.0

# Базы данных
asyncpg==0.29.0
redis==5.0.1

# Логирование
structlog==23.2.0
```

---

### Шаг 1.2: Создать agent_base.py

```python
# agent_runtime/agent_base.py

"""
Базовый класс для всех агентов
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)


class AgentTemplate(BaseModel):
    """Шаблон агента из YAML"""
    name: str
    description: str
    system_prompt: str
    model: str
    provider: str = "anthropic"
    tools: List[str] = []
    max_iterations: int = 10
    temperature: float = 0.7
    max_tokens: int = 4000
    enabled: bool = True
    tags: List[str] = []


class Message(BaseModel):
    """Сообщение в диалоге"""
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = datetime.utcnow()


class TaskInput(BaseModel):
    """Входные данные задачи"""
    task_id: str
    input: Dict[str, Any]
    context: Optional[Dict[str, Any]] = None


class TaskResult(BaseModel):
    """Результат выполнения задачи"""
    task_id: str
    status: str  # "success", "error", "partial"
    result: Any
    error: Optional[str] = None
    iterations: int = 0
    execution_time: float = 0.0


class Agent:
    """
    Базовый класс агента
    
    Каждый агент:
    - Загружает свой шаблон
    - Инициализирует LLM клиент
    - Имеет набор tools
    - Может выполнять задачи
    """
    
    def __init__(
        self,
        template: AgentTemplate,
        llm_client: Any,
        tools: Dict[str, Any] = None
    ):
        self.template = template
        self.llm_client = llm_client
        self.tools = tools or {}
        self.conversation_history: List[Message] = []
        
        logger.info(
            f"Agent initialized: {template.name} "
            f"(model: {template.model}, provider: {template.provider})"
        )
    
    async def execute(self, task_input: TaskInput) -> TaskResult:
        """
        Выполнить задачу
        
        Args:
            task_input: Входные данные задачи
            
        Returns:
            TaskResult с результатом выполнения
        """
        import time
        start_time = time.time()
        
        logger.info(f"Executing task {task_input.task_id}")
        
        try:
            # Формируем промпт из входных данных
            user_message = self._format_input(task_input.input)
            
            # Добавляем в историю
            self.conversation_history.append(
                Message(role="user", content=user_message)
            )
            
            # Вызываем LLM
            response = await self._call_llm()
            
            # Добавляем ответ в историю
            assistant_message = self._extract_text(response)
            self.conversation_history.append(
                Message(role="assistant", content=assistant_message)
            )
            
            # Формируем результат
            result = TaskResult(
                task_id=task_input.task_id,
                status="success",
                result={
                    "answer": assistant_message,
                    "model": self.template.model,
                    "agent": self.template.name
                },
                iterations=1,
                execution_time=time.time() - start_time
            )
            
            logger.info(
                f"Task {task_input.task_id} completed successfully "
                f"in {result.execution_time:.2f}s"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Task {task_input.task_id} failed: {e}")
            return TaskResult(
                task_id=task_input.task_id,
                status="error",
                result=None,
                error=str(e),
                execution_time=time.time() - start_time
            )
    
    def _format_input(self, input_data: Dict[str, Any]) -> str:
        """Форматировать входные данные в промпт"""
        
        # Базовое форматирование
        if "query" in input_data:
            return input_data["query"]
        elif "question" in input_data:
            return input_data["question"]
        elif "task" in input_data:
            return input_data["task"]
        else:
            # Сериализуем весь dict
            return str(input_data)
    
    async def _call_llm(self) -> Any:
        """
        Вызов LLM API
        
        Returns:
            Response от LLM
        """
        
        # Формируем messages
        messages = [
            {"role": msg.role, "content": msg.content}
            for msg in self.conversation_history
        ]
        
        if self.template.provider == "anthropic":
            response = await self.llm_client.messages.create(
                model=self.template.model,
                max_tokens=self.template.max_tokens,
                temperature=self.template.temperature,
                system=self.template.system_prompt,
                messages=messages
            )
            return response
            
        elif self.template.provider == "openai":
            # Добавляем system prompt как первое сообщение
            full_messages = [
                {"role": "system", "content": self.template.system_prompt}
            ] + messages
            
            response = await self.llm_client.chat.completions.create(
                model=self.template.model,
                messages=full_messages,
                max_tokens=self.template.max_tokens,
                temperature=self.template.temperature
            )
            return response
        
        else:
            raise ValueError(f"Unknown provider: {self.template.provider}")
    
    def _extract_text(self, response: Any) -> str:
        """Извлечь текст из ответа LLM"""
        
        if self.template.provider == "anthropic":
            # Anthropic response structure
            return response.content[0].text
            
        elif self.template.provider == "openai":
            # OpenAI response structure
            return response.choices[0].message.content
        
        return str(response)
    
    async def reset_conversation(self):
        """Очистить историю разговора"""
        self.conversation_history = []
        logger.info(f"Conversation history reset for {self.template.name}")
```

---

### Шаг 1.3: Создать agent_factory.py

```python
# agent_runtime/agent_factory.py

"""
Фабрика для создания агентов из шаблонов
"""

import yaml
import os
from typing import Dict, List
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI
import logging

from agent_base import Agent, AgentTemplate

logger = logging.getLogger(__name__)


class AgentFactory:
    """Фабрика для создания агентов"""
    
    def __init__(self, templates_path: str = "/app/agents/templates.yaml"):
        self.templates_path = templates_path
        self.templates_cache: Dict[str, AgentTemplate] = {}
        
        # Инициализируем LLM клиенты
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")
        
        if anthropic_key:
            self.anthropic_client = AsyncAnthropic(api_key=anthropic_key)
            logger.info("Anthropic client initialized")
        else:
            self.anthropic_client = None
            logger.warning("Anthropic API key not found")
        
        if openai_key:
            self.openai_client = AsyncOpenAI(api_key=openai_key)
            logger.info("OpenAI client initialized")
        else:
            self.openai_client = None
            logger.warning("OpenAI API key not found")
    
    async def load_template(self, template_name: str) -> AgentTemplate:
        """
        Загрузить шаблон из YAML файла
        
        Args:
            template_name: Имя шаблона (например, "research_agent")
            
        Returns:
            AgentTemplate объект
        """
        
        # Проверяем кеш
        if template_name in self.templates_cache:
            logger.debug(f"Template {template_name} loaded from cache")
            return self.templates_cache[template_name]
        
        # Загружаем из файла
        logger.info(f"Loading template {template_name} from {self.templates_path}")
        
        with open(self.templates_path, 'r') as f:
            data = yaml.safe_load(f)
        
        # Находим нужный шаблон
        for agent_data in data.get('agents', []):
            if agent_data.get('name') == template_name:
                template = AgentTemplate(**agent_data)
                
                # Кешируем
                self.templates_cache[template_name] = template
                
                logger.info(
                    f"Template {template_name} loaded successfully "
                    f"(model: {template.model}, provider: {template.provider})"
                )
                
                return template
        
        raise ValueError(f"Template '{template_name}' not found in {self.templates_path}")
    
    def list_templates(self) -> List[str]:
        """Список всех доступных шаблонов"""
        
        with open(self.templates_path, 'r') as f:
            data = yaml.safe_load(f)
        
        return [agent.get('name') for agent in data.get('agents', [])]
    
    async def create_agent(self, template: AgentTemplate) -> Agent:
        """
        Создать экземпляр агента из шаблона
        
        Args:
            template: Шаблон агента
            
        Returns:
            Экземпляр Agent
        """
        
        logger.info(f"Creating agent from template: {template.name}")
        
        # Выбираем LLM клиент
        if template.provider == "anthropic":
            if not self.anthropic_client:
                raise ValueError("Anthropic API key not configured")
            llm_client = self.anthropic_client
            
        elif template.provider == "openai":
            if not self.openai_client:
                raise ValueError("OpenAI API key not configured")
            llm_client = self.openai_client
            
        else:
            raise ValueError(f"Unknown provider: {template.provider}")
        
        # Инициализируем tools (пока пустые, можно расширить)
        tools = await self._initialize_tools(template.tools)
        
        # Создаем агент
        agent = Agent(
            template=template,
            llm_client=llm_client,
            tools=tools
        )
        
        logger.info(f"Agent {template.name} created successfully")
        
        return agent
    
    async def _initialize_tools(self, tool_names: List[str]) -> Dict:
        """
        Инициализировать инструменты для агента
        
        TODO: Реализовать полноценные tools
        """
        tools = {}
        
        # Заглушки для tools
        for tool_name in tool_names:
            tools[tool_name] = None  # Placeholder
            logger.debug(f"Tool {tool_name} registered (placeholder)")
        
        return tools
```

---

### Шаг 1.4: Создать main.py (FastAPI приложение)

```python
# agent_runtime/main.py

"""
Agent Runtime - FastAPI приложение
Запускается как отдельный контейнер в Kubernetes
"""

import os
import asyncio
import logging
from fastapi import FastAPI, HTTPException
from contextlib import asynccontextmanager

from agent_factory import AgentFactory
from agent_base import Agent, TaskInput, TaskResult, AgentTemplate

# Настройка логирования
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Глобальные переменные
agent: Agent = None
agent_factory: AgentFactory = None
agent_template: AgentTemplate = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle управление приложением"""
    
    global agent, agent_factory, agent_template
    
    # Startup
    logger.info("Starting Agent Runtime...")
    
    # Получаем имя шаблона из переменной окружения
    template_name = os.getenv("AGENT_TEMPLATE")
    if not template_name:
        raise ValueError("AGENT_TEMPLATE environment variable not set")
    
    logger.info(f"Agent template: {template_name}")
    
    # Создаем фабрику
    agent_factory = AgentFactory()
    
    # Загружаем шаблон
    agent_template = await agent_factory.load_template(template_name)
    
    # Создаем агент
    agent = await agent_factory.create_agent(agent_template)
    
    logger.info(f"✅ Agent {template_name} started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Agent Runtime...")


# FastAPI приложение
app = FastAPI(
    title="Agent Runtime",
    description="Universal agent container",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "agent": agent_template.name if agent_template else "not_initialized",
        "model": agent_template.model if agent_template else None
    }


@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint"""
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not ready")
    
    return {
        "ready": True,
        "agent": agent_template.name
    }


@app.post("/execute", response_model=TaskResult)
async def execute_task(task_input: TaskInput) -> TaskResult:
    """
    Выполнить задачу
    
    Вызывается Orchestrator'ом когда нужно выполнить задачу
    """
    
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    logger.info(f"Received task: {task_input.task_id}")
    
    try:
        result = await agent.execute(task_input)
        return result
        
    except Exception as e:
        logger.error(f"Error executing task {task_input.task_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reset")
async def reset_conversation():
    """Очистить историю разговора агента"""
    
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    await agent.reset_conversation()
    
    return {"status": "conversation_reset"}


@app.get("/info")
async def get_agent_info():
    """Информация об агенте"""
    
    if agent_template is None:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    return {
        "name": agent_template.name,
        "description": agent_template.description,
        "model": agent_template.model,
        "provider": agent_template.provider,
        "tools": agent_template.tools,
        "max_iterations": agent_template.max_iterations,
        "temperature": agent_template.temperature,
        "max_tokens": agent_template.max_tokens,
        "tags": agent_template.tags
    }


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", "8080"))
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        log_level=os.getenv("LOG_LEVEL", "info").lower()
    )
```

---

### Шаг 1.5: Создать Dockerfile

```dockerfile
# agent_runtime/Dockerfile

FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY agent_runtime/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy agent runtime code
COPY agent_runtime/ ./

# Copy agent templates
COPY agents/templates.yaml ./agents/

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8080/health')"

# Run agent
CMD ["python", "main.py"]
```

---

### Шаг 1.6: Тестирование Agent Runtime

```bash
# 1. Сборка образа (из корня проекта)
cd /Users/Andrei_Shtanakov/ai-agent-management-system
eval $(minikube docker-env)
docker build -t agent-runtime:latest -f agent_runtime/Dockerfile .

# 2. Тестовый запуск локально
docker run -it --rm \
  -e AGENT_TEMPLATE=research_agent \
  -e ANTHROPIC_API_KEY=your-key \
  -p 8080:8080 \
  agent-runtime:latest

# 3. Проверка health
curl http://localhost:8080/health

# 4. Проверка info
curl http://localhost:8080/info

# 5. Тестовая задача
curl -X POST http://localhost:8080/execute \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "test-001",
    "input": {
      "query": "What is AI?"
    }
  }'
```

---

## ✅ Чеклист Этапа 1

- [ ] Создана директория `agent_runtime/`
- [ ] Создан `requirements.txt`
- [ ] Создан `agent_base.py`
- [ ] Создан `agent_factory.py`
- [ ] Создан `main.py`
- [ ] Создан `Dockerfile`
- [ ] Образ собирается без ошибок
- [ ] Health endpoint работает
- [ ] Info endpoint возвращает данные шаблона
- [ ] Execute endpoint принимает и обрабатывает задачи
- [ ] Тестовая задача выполняется успешно

---

## 🎯 ЭТАП 2: Orchestrator для Kubernetes (2-3 часа)

### Описание
Обновить существующий Orchestrator для работы с Kubernetes API и HTTP вызовами к agent pod'ам.

---

### Шаг 2.1: Создать k8s_orchestrator.py

```python
# src/orchestrator/k8s_orchestrator.py

"""
Kubernetes Orchestrator
Управляет агентами как Kubernetes Pod'ами
"""

from kubernetes import client, config
from kubernetes.client.rest import ApiException
import httpx
import asyncio
import logging
from typing import Dict, List, Optional
import os

logger = logging.getLogger(__name__)


class KubernetesAgentOrchestrator:
    """
    Orchestrator который работает с агентами как с Kubernetes Pod'ами
    """
    
    def __init__(self, namespace: str = "agent-system"):
        self.namespace = namespace
        
        # Load Kubernetes config
        try:
            # Внутри pod'а
            config.load_incluster_config()
            logger.info("Loaded in-cluster Kubernetes config")
        except:
            # Локально (для разработки)
            config.load_kube_config()
            logger.info("Loaded local Kubernetes config")
        
        # Kubernetes API clients
        self.k8s_core = client.CoreV1Api()
        self.k8s_apps = client.AppsV1Api()
        
        # Pod registry
        self.agent_pods: Dict[str, List[Dict]] = {}
        
        logger.info(f"Orchestrator initialized for namespace: {namespace}")
    
    async def find_available_pod(self, agent_type: str) -> Optional[Dict]:
        """
        Найти доступный pod для агента
        
        Args:
            agent_type: Тип агента (research, code, rag, и т.д.)
            
        Returns:
            Dict с информацией о pod'е или None
        """
        
        label_selector = f"agent-type={agent_type}"
        
        try:
            pods = self.k8s_core.list_namespaced_pod(
                namespace=self.namespace,
                label_selector=label_selector
            )
            
            for pod in pods.items:
                # Проверяем что pod готов
                if pod.status.phase == "Running":
                    # Проверяем readiness
                    conditions = pod.status.conditions or []
                    is_ready = any(
                        c.type == "Ready" and c.status == "True"
                        for c in conditions
                    )
                    
                    if is_ready:
                        return {
                            "pod_name": pod.metadata.name,
                            "pod_ip": pod.status.pod_ip,
                            "endpoint": f"http://{pod.status.pod_ip}:8080",
                            "node": pod.spec.node_name
                        }
            
            logger.warning(f"No available pods found for agent type: {agent_type}")
            return None
            
        except ApiException as e:
            logger.error(f"Error finding pods: {e}")
            return None
    
    async def execute_task(
        self,
        task_id: str,
        agent_type: str,
        input_data: Dict
    ) -> Dict:
        """
        Выполнить задачу на агенте
        
        Args:
            task_id: Уникальный ID задачи
            agent_type: Тип агента (research_agent, code_agent, и т.д.)
            input_data: Входные данные
            
        Returns:
            Результат выполнения
        """
        
        logger.info(f"Executing task {task_id} with agent type {agent_type}")
        
        # Находим доступный pod
        pod = await self.find_available_pod(agent_type)
        
        if not pod:
            raise RuntimeError(
                f"No available pods for agent type: {agent_type}. "
                "Consider scaling up the deployment."
            )
        
        # Формируем запрос
        task_request = {
            "task_id": task_id,
            "input": input_data
        }
        
        # Вызываем агент через HTTP
        async with httpx.AsyncClient(timeout=300.0) as client:
            try:
                response = await client.post(
                    f"{pod['endpoint']}/execute",
                    json=task_request
                )
                
                response.raise_for_status()
                result = response.json()
                
                logger.info(
                    f"Task {task_id} completed on pod {pod['pod_name']} "
                    f"in {result.get('execution_time', 0):.2f}s"
                )
                
                return result
                
            except httpx.HTTPError as e:
                logger.error(
                    f"HTTP error calling pod {pod['pod_name']}: {e}"
                )
                raise
    
    async def execute_concurrent(
        self,
        task_id: str,
        agent_type: str,
        input_data: Dict,
        num_agents: int = 3
    ) -> List[Dict]:
        """
        Выполнить задачу параллельно на нескольких агентах
        
        Args:
            task_id: Базовый ID задачи
            agent_type: Тип агента
            input_data: Входные данные
            num_agents: Количество агентов для параллельного выполнения
            
        Returns:
            Список результатов от всех агентов
        """
        
        logger.info(
            f"Executing concurrent task {task_id} "
            f"with {num_agents} agents of type {agent_type}"
        )
        
        # Создаем задачи для каждого агента
        tasks = []
        for i in range(num_agents):
            subtask_id = f"{task_id}_concurrent_{i}"
            task = self.execute_task(subtask_id, agent_type, input_data)
            tasks.append(task)
        
        # Выполняем параллельно
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Фильтруем успешные результаты
        successful_results = [
            r for r in results
            if not isinstance(r, Exception)
        ]
        
        logger.info(
            f"Concurrent task {task_id} completed: "
            f"{len(successful_results)}/{num_agents} succeeded"
        )
        
        return successful_results
    
    async def scale_deployment(self, agent_type: str, replicas: int):
        """
        Масштабировать deployment агентов
        
        Args:
            agent_type: Тип агента
            replicas: Желаемое количество реплик
        """
        
        deployment_name = f"{agent_type}-pool"
        
        try:
            # Получаем текущий deployment
            deployment = self.k8s_apps.read_namespaced_deployment(
                name=deployment_name,
                namespace=self.namespace
            )
            
            # Обновляем replicas
            deployment.spec.replicas = replicas
            
            # Применяем изменения
            self.k8s_apps.patch_namespaced_deployment_scale(
                name=deployment_name,
                namespace=self.namespace,
                body={"spec": {"replicas": replicas}}
            )
            
            logger.info(
                f"Scaled {deployment_name} to {replicas} replicas"
            )
            
        except ApiException as e:
            logger.error(f"Error scaling deployment: {e}")
            raise
    
    async def get_agent_stats(self, agent_type: str) -> Dict:
        """
        Получить статистику по агентам определенного типа
        
        Returns:
            Dict со статистикой
        """
        
        label_selector = f"agent-type={agent_type}"
        
        try:
            pods = self.k8s_core.list_namespaced_pod(
                namespace=self.namespace,
                label_selector=label_selector
            )
            
            total_pods = len(pods.items)
            running_pods = sum(
                1 for pod in pods.items
                if pod.status.phase == "Running"
            )
            ready_pods = sum(
                1 for pod in pods.items
                if any(
                    c.type == "Ready" and c.status == "True"
                    for c in (pod.status.conditions or [])
                )
            )
            
            return {
                "agent_type": agent_type,
                "total_pods": total_pods,
                "running_pods": running_pods,
                "ready_pods": ready_pods,
                "pending_pods": total_pods - running_pods
            }
            
        except ApiException as e:
            logger.error(f"Error getting agent stats: {e}")
            return {}
```

---

### Шаг 2.2: Создать FastAPI сервис для Orchestrator

```python
# src/orchestrator/main.py

"""
Orchestrator FastAPI Service
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Optional
import logging
import os

from k8s_orchestrator import KubernetesAgentOrchestrator

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

app = FastAPI(title="Agent Orchestrator", version="1.0.0")

# Global orchestrator
orchestrator = KubernetesAgentOrchestrator(
    namespace=os.getenv("NAMESPACE", "agent-system")
)


class TaskRequest(BaseModel):
    task_id: str
    agent_type: str
    input: Dict


class ConcurrentTaskRequest(BaseModel):
    task_id: str
    agent_type: str
    input: Dict
    num_agents: int = 3


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.post("/tasks")
async def create_task(request: TaskRequest):
    """Создать и выполнить задачу"""
    try:
        result = await orchestrator.execute_task(
            task_id=request.task_id,
            agent_type=request.agent_type,
            input_data=request.input
        )
        return result
    except Exception as e:
        logger.error(f"Error executing task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tasks/concurrent")
async def create_concurrent_task(request: ConcurrentTaskRequest):
    """Создать и выполнить конкурентную задачу"""
    try:
        results = await orchestrator.execute_concurrent(
            task_id=request.task_id,
            agent_type=request.agent_type,
            input_data=request.input,
            num_agents=request.num_agents
        )
        return {"results": results, "count": len(results)}
    except Exception as e:
        logger.error(f"Error executing concurrent task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/agents/{agent_type}/stats")
async def get_agent_stats(agent_type: str):
    """Получить статистику по агентам"""
    stats = await orchestrator.get_agent_stats(agent_type)
    return stats


@app.post("/agents/{agent_type}/scale")
async def scale_agents(agent_type: str, replicas: int):
    """Масштабировать агентов"""
    try:
        await orchestrator.scale_deployment(agent_type, replicas)
        return {"status": "scaled", "agent_type": agent_type, "replicas": replicas}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

### Шаг 2.3: Создать Dockerfile для Orchestrator

```dockerfile
# src/orchestrator/Dockerfile

FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install kubernetes

# Copy orchestrator code
COPY src/orchestrator/ ./

# Expose port
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8000/health')"

CMD ["python", "main.py"]
```

---

### Шаг 2.4: Создать Kubernetes Deployment для Orchestrator

```yaml
# k8s/deployments/orchestrator.yaml

apiVersion: apps/v1
kind: Deployment
metadata:
  name: orchestrator
  namespace: agent-system
  labels:
    component: orchestrator
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orchestrator
  template:
    metadata:
      labels:
        app: orchestrator
        component: orchestrator
    spec:
      serviceAccountName: orchestrator-sa  # Нужны права для K8s API
      containers:
      - name: orchestrator
        image: orchestrator:latest
        imagePullPolicy: Never
        env:
        - name: NAMESPACE
          value: "agent-system"
        - name: LOG_LEVEL
          value: "INFO"
        ports:
        - containerPort: 8000
          name: http
        resources:
          requests:
            cpu: 250m
            memory: 512Mi
          limits:
            cpu: 1000m
            memory: 2Gi
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 10
---
# ServiceAccount для Orchestrator (доступ к K8s API)
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orchestrator-sa
  namespace: agent-system
---
# ClusterRole с необходимыми правами
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: orchestrator-role
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["apps"]
  resources: ["deployments", "deployments/scale"]
  verbs: ["get", "list", "patch", "update"]
---
# Bind Role к ServiceAccount
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: orchestrator-binding
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: orchestrator-role
subjects:
- kind: ServiceAccount
  name: orchestrator-sa
  namespace: agent-system
```

---

## ✅ Чеклист Этапа 2

- [ ] Создан `k8s_orchestrator.py`
- [ ] Создан `main.py` для Orchestrator
- [ ] Создан `Dockerfile` для Orchestrator
- [ ] Создан Kubernetes Deployment с RBAC
- [ ] Orchestrator может находить pod'ы через K8s API
- [ ] Orchestrator может вызывать agent pod'ы через HTTP
- [ ] Конкурентное выполнение работает
- [ ] Масштабирование работает

---

## 🎯 ЭТАП 3: Services манифесты (30 минут)

### Шаг 3.1: Создать Services для всех компонентов

```yaml
# k8s/services/services.yaml

# Orchestrator Service
apiVersion: v1
kind: Service
metadata:
  name: orchestrator
  namespace: agent-system
  labels:
    component: orchestrator
spec:
  type: ClusterIP
  ports:
  - port: 8000
    targetPort: 8000
    name: http
  selector:
    app: orchestrator
---
# API Gateway Service (NodePort для доступа извне)
apiVersion: v1
kind: Service
metadata:
  name: api-gateway
  namespace: agent-system
  labels:
    component: api-gateway
spec:
  type: NodePort
  ports:
  - port: 8000
    targetPort: 8000
    nodePort: 30001
    name: http
  selector:
    app: api-gateway
---
# Human Proxy Service (NodePort для WebSocket)
apiVersion: v1
kind: Service
metadata:
  name: human-proxy
  namespace: agent-system
  labels:
    component: human-proxy
spec:
  type: NodePort
  ports:
  - port: 8000
    targetPort: 8000
    nodePort: 30004
    name: http
  selector:
    app: human-proxy
---
# Web UI Service (NodePort)
apiVersion: v1
kind: Service
metadata:
  name: web-ui
  namespace: agent-system
  labels:
    component: web-ui
spec:
  type: NodePort
  ports:
  - port: 3000
    targetPort: 3000
    nodePort: 30000
    name: http
  selector:
    app: web-ui
---
# Agent Pool Services (ClusterIP - внутренний доступ)
apiVersion: v1
kind: Service
metadata:
  name: research-agent-pool
  namespace: agent-system
spec:
  type: ClusterIP
  ports:
  - port: 8080
    targetPort: 8080
  selector:
    agent-type: research
---
apiVersion: v1
kind: Service
metadata:
  name: code-agent-pool
  namespace: agent-system
spec:
  type: ClusterIP
  ports:
  - port: 8080
    targetPort: 8080
  selector:
    agent-type: code
---
apiVersion: v1
kind: Service
metadata:
  name: rag-agent-pool
  namespace: agent-system
spec:
  type: ClusterIP
  ports:
  - port: 8080
    targetPort: 8080
  selector:
    agent-type: rag
```

---

## ✅ Чеклист Этапа 3

- [ ] Созданы Services для всех компонентов
- [ ] NodePort services доступны извне Minikube
- [ ] ClusterIP services работают внутри кластера

---

## 🎯 ЭТАП 4: Интеграционное тестирование (1 час)

### Шаг 4.1: Сборка всех образов

```bash
#!/bin/bash
# build-all.sh

cd /Users/Andrei_Shtanakov/ai-agent-management-system

# Использовать Docker daemon Minikube
eval $(minikube docker-env)

# Agent Runtime
echo "Building agent-runtime..."
docker build -t agent-runtime:latest -f agent_runtime/Dockerfile .

# Orchestrator
echo "Building orchestrator..."
docker build -t orchestrator:latest -f src/orchestrator/Dockerfile .

# API Gateway
echo "Building api-gateway..."
docker build -t api-gateway:latest -f src/api_gateway/Dockerfile .

# Human Proxy
echo "Building human-proxy..."
docker build -t human-proxy:latest -f src/human_proxy/Dockerfile .

# Web UI
echo "Building web-ui..."
docker build -t web-ui:latest -f src/web_ui/Dockerfile .

echo "✅ All images built successfully!"
```

---

### Шаг 4.2: Развертывание

```bash
# Запустить скрипт деплоя
chmod +x deploy-minikube.sh
./deploy-minikube.sh
```

---

### Шаг 4.3: Тестирование end-to-end

```bash
# 1. Проверить что все pod'ы запущены
kubectl get pods -n agent-system

# 2. Проверить Services
kubectl get svc -n agent-system

# 3. Port-forward для API Gateway
kubectl port-forward svc/api-gateway 8000:8000 -n agent-system &

# 4. Тестовая задача через API Gateway
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "test-001",
    "agent_type": "research",
    "input": {
      "query": "What are the latest AI trends in 2025?"
    }
  }'

# 5. Конкурентная задача
curl -X POST http://localhost:8000/api/tasks/concurrent \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "concurrent-001",
    "agent_type": "research",
    "input": {
      "query": "Compare top 3 AI frameworks"
    },
    "num_agents": 3
  }'

# 6. Масштабирование
curl -X POST http://localhost:8000/api/agents/research/scale?replicas=5

# 7. Статистика
curl http://localhost:8000/api/agents/research/stats
```

---

## ✅ Финальный чеклист

### Agent Runtime:
- [ ] Собирается без ошибок
- [ ] Запускается в Kubernetes
- [ ] Health/Ready endpoints работают
- [ ] Выполняет задачи успешно

### Orchestrator:
- [ ] Собирается без ошибок
- [ ] Имеет доступ к K8s API (RBAC)
- [ ] Находит agent pod'ы
- [ ] Вызывает agent pod'ы через HTTP
- [ ] Конкурентное выполнение работает
- [ ] Масштабирование работает

### Integration:
- [ ] API Gateway → Orchestrator работает
- [ ] Orchestrator → Agent Pods работает
- [ ] End-to-end задача выполняется
- [ ] Конкурентные задачи работают
- [ ] HPA масштабирует pod'ы автоматически

### Production Ready:
- [ ] Все логи пишутся корректно
- [ ] Metrics доступны
- [ ] Health checks работают
- [ ] Services доступны

---

## 📚 Дополнительные ресурсы

### Документация:
- MINIKUBE_DEPLOYMENT.md - инструкции по развертыванию
- MINIKUBE_MIGRATION.md - объяснение архитектуры
- TECHNICAL_SPEC.md - полное ТЗ

### Отладка:
```bash
# Логи pod'а
kubectl logs -f <pod-name> -n agent-system

# Вход в pod
kubectl exec -it <pod-name> -n agent-system -- /bin/bash

# Describe pod
kubectl describe pod <pod-name> -n agent-system

# Events
kubectl get events -n agent-system --sort-by='.lastTimestamp'
```

---

## 🎉 Готово!

После выполнения всех этапов система будет полностью работоспособна на Minikube с:
- ✅ Динамическим созданием агентов
- ✅ Автомасштабированием
- ✅ Конкурентным выполнением
- ✅ Production-ready архитектурой

**Общее время выполнения: 6-8 часов**

---

*Этот файл создан для упрощения реализации оставшихся компонентов системы. Следуйте шагам последовательно для успешного завершения проекта.*
