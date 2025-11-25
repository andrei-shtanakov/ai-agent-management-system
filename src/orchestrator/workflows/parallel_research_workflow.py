"""
Parallel Research Workflow

Демонстрация параллельной работы агентов:
1. Несколько research агентов ищут информацию параллельно
2. Результаты сохраняются в RAG
3. Несколько evaluator агентов анализируют параллельно
4. Orchestrator выбирает лучшее заключение
"""

import asyncio
import time
import httpx
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class ParallelResearchWorkflow:
    """
    Workflow для демонстрации параллельной работы агентов
    """

    def __init__(self, namespace: str = "ai-agents"):
        """
        Initialize workflow

        Args:
            namespace: Kubernetes namespace where agents are deployed
        """
        self.namespace = namespace
        self.http_client = httpx.AsyncClient(timeout=300.0)

    async def execute(
        self,
        research_query: str,
        num_research_agents: int = 3,
        num_evaluator_agents: int = 3
    ) -> Dict[str, Any]:
        """
        Выполнить полный цикл параллельного исследования

        Args:
            research_query: Тема для исследования
            num_research_agents: Количество агентов для поиска (1-5)
            num_evaluator_agents: Количество агентов для анализа (1-5)

        Returns:
            Dict с результатами и метриками
        """
        workflow_start = time.time()

        logger.info(f"Starting parallel research workflow: {research_query}")
        logger.info(f"Research agents: {num_research_agents}, Evaluator agents: {num_evaluator_agents}")

        # ЭТАП 1: Параллельный поиск
        logger.info("Stage 1: Parallel Research")
        research_start = time.time()
        research_results = await self._parallel_research(
            research_query,
            num_research_agents
        )
        research_duration = time.time() - research_start
        logger.info(f"Research completed in {research_duration:.2f}s")

        # ЭТАП 2: Сохранение в RAG
        logger.info("Stage 2: Saving to RAG")
        rag_start = time.time()
        rag_docs = await self._save_to_rag(research_results)
        rag_duration = time.time() - rag_start
        logger.info(f"RAG save completed in {rag_duration:.2f}s")

        # ЭТАП 3: Параллельный анализ
        logger.info("Stage 3: Parallel Analysis")
        analysis_start = time.time()
        analysis_results = await self._parallel_analysis(
            research_query,
            num_evaluator_agents
        )
        analysis_duration = time.time() - analysis_start
        logger.info(f"Analysis completed in {analysis_duration:.2f}s")

        # ЭТАП 4: Выбор лучшего
        logger.info("Stage 4: Selecting best conclusion")
        best_conclusion = self._select_best(analysis_results)

        workflow_duration = time.time() - workflow_start

        result = {
            "workflow": "parallel_research",
            "query": research_query,
            "stages": {
                "research": {
                    "num_agents": num_research_agents,
                    "successful": len(research_results),
                    "duration_seconds": research_duration,
                    "results": research_results
                },
                "rag": {
                    "documents_saved": len(rag_docs),
                    "duration_seconds": rag_duration
                },
                "analysis": {
                    "num_agents": num_evaluator_agents,
                    "successful": len(analysis_results),
                    "duration_seconds": analysis_duration,
                    "results": analysis_results
                },
                "conclusion": best_conclusion
            },
            "metrics": {
                "total_duration_seconds": workflow_duration,
                "total_agents_used": num_research_agents + num_evaluator_agents,
                "average_agent_time": workflow_duration / (num_research_agents + num_evaluator_agents)
            }
        }

        logger.info(f"Workflow completed in {workflow_duration:.2f}s")
        return result

    async def _parallel_research(self, query: str, num_agents: int) -> List[Dict[str, Any]]:
        """
        Параллельный поиск информации

        Args:
            query: Запрос для исследования
            num_agents: Количество агентов

        Returns:
            Список результатов от успешных агентов
        """
        logger.info(f"Starting {num_agents} research agents in parallel")

        # Создаем задачи для каждого агента
        tasks = []
        for i in range(num_agents):
            task_id = f"research_{i}_{int(time.time())}"

            # Варьируем фокус для каждого агента
            focus_variations = [
                "technical aspects",
                "practical applications",
                "advantages and disadvantages",
                "use cases",
                "future trends"
            ]
            focus = focus_variations[i % len(focus_variations)]

            task = self._call_agent(
                agent_type="research",
                task_id=task_id,
                query=f"{query} (focus on {focus})"
            )
            tasks.append(task)

        # Выполняем все параллельно
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Фильтруем успешные результаты
        successful = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Research agent {i} failed: {result}")
            else:
                successful.append(result)

        logger.info(f"Research completed: {len(successful)}/{num_agents} succeeded")
        return successful

    async def _save_to_rag(self, research_results: List[Dict[str, Any]]) -> List[str]:
        """
        Сохранить результаты исследования в RAG

        Args:
            research_results: Результаты от research агентов

        Returns:
            Список ID сохраненных документов
        """
        logger.info(f"Saving {len(research_results)} documents to RAG")

        rag_docs = []
        for i, result in enumerate(research_results):
            try:
                task_id = f"rag_save_{i}_{int(time.time())}"

                # Извлекаем текст результата
                result_text = result.get("output_data", {}).get("result", "")

                # Сохраняем в RAG
                rag_result = await self._call_agent(
                    agent_type="rag",
                    task_id=task_id,
                    query=f"Save this research result: {result_text[:500]}..."  # Limit length
                )

                doc_id = rag_result.get("task_id", task_id)
                rag_docs.append(doc_id)

            except Exception as e:
                logger.error(f"Failed to save document {i} to RAG: {e}")

        logger.info(f"Saved {len(rag_docs)} documents to RAG")
        return rag_docs

    async def _parallel_analysis(self, query: str, num_agents: int) -> List[Dict[str, Any]]:
        """
        Параллельный анализ с использованием RAG

        Args:
            query: Исходный запрос
            num_agents: Количество агентов для анализа

        Returns:
            Список результатов анализа
        """
        logger.info(f"Starting {num_agents} evaluator agents in parallel")

        tasks = []
        for i in range(num_agents):
            task_id = f"analysis_{i}_{int(time.time())}"

            # Разные перспективы анализа
            perspectives = [
                "critical analysis",
                "comparative perspective",
                "practical implications",
                "innovation potential",
                "challenges and solutions"
            ]
            perspective = perspectives[i % len(perspectives)]

            task = self._call_agent(
                agent_type="evaluator",
                task_id=task_id,
                query=f"Analyze: {query} (from {perspective} perspective, use RAG context if available)"
            )
            tasks.append(task)

        # Выполняем параллельно
        results = await asyncio.gather(*tasks, return_exceptions=True)

        successful = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Evaluator agent {i} failed: {result}")
            else:
                successful.append(result)

        logger.info(f"Analysis completed: {len(successful)}/{num_agents} succeeded")
        return successful

    def _select_best(self, analysis_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Выбрать лучшее заключение среди всех анализов

        Args:
            analysis_results: Результаты от evaluator агентов

        Returns:
            Лучший результат с метриками
        """
        if not analysis_results:
            return {
                "best": None,
                "reason": "No analysis results available",
                "all_scores": []
            }

        # Простой scoring на основе длины и качества ответа
        scored = []
        for result in analysis_results:
            answer = result.get("output_data", {}).get("result", "")

            # Метрики качества
            word_count = len(answer.split())
            char_count = len(answer)

            # Простой score (можно улучшить)
            score = word_count * 1.0 + (char_count / 100) * 0.5

            scored.append({
                "task_id": result.get("task_id"),
                "answer": answer,
                "score": score,
                "word_count": word_count,
                "char_count": char_count
            })

        # Сортируем по score
        scored.sort(key=lambda x: x["score"], reverse=True)

        best = scored[0] if scored else None

        logger.info(
            f"Best conclusion selected: task_id={best.get('task_id') if best else 'none'}, "
            f"score={best.get('score', 0):.2f}"
        )

        return {
            "best": best,
            "reason": f"Highest score: {best.get('score', 0):.2f}" if best else "No results",
            "all_scores": [
                {
                    "task_id": s["task_id"],
                    "score": s["score"],
                    "word_count": s["word_count"]
                }
                for s in scored
            ]
        }

    async def _call_agent(
        self,
        agent_type: str,
        task_id: str,
        query: str
    ) -> Dict[str, Any]:
        """
        Вызвать агент через Kubernetes service

        Args:
            agent_type: Тип агента (research, evaluator, rag, code)
            task_id: ID задачи
            query: Запрос для агента

        Returns:
            Результат выполнения задачи
        """
        # Kubernetes service endpoint
        service_url = f"http://{agent_type}-agent-pool.{self.namespace}.svc.cluster.local:8000"

        # Формируем запрос
        payload = {
            "task_id": task_id,
            "input_data": {
                "query": query
            },
            "timeout_seconds": 120
        }

        try:
            logger.debug(f"Calling {agent_type} agent: {task_id}")

            response = await self.http_client.post(
                f"{service_url}/execute",
                json=payload,
                timeout=150.0
            )

            response.raise_for_status()
            result = response.json()

            logger.debug(f"Agent {agent_type} completed task {task_id}")
            return result

        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling {agent_type} agent: {e}")
            raise
        except Exception as e:
            logger.error(f"Error calling {agent_type} agent: {e}")
            raise

    async def close(self):
        """Закрыть HTTP клиент"""
        await self.http_client.aclose()
