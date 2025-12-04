from typing import Dict, Any, List
from pydantic import BaseModel
from openai import AsyncOpenAI
import re


class EvaluationResult(BaseModel):
    """Stores evaluation results from multiple criteria"""
    passed: bool
    average_score: float
    details: Dict[str, Dict[str, Any]]


class Evaluator:
    """
    Multi-criteria evaluator for agent outputs.
    
    Evaluation criteria:
    1. Relevance - How relevant is the output to the input
    2. Quality - Overall quality and coherence
    3. Completeness - Does it address all aspects
    4. Length - Appropriate length (not too short/long)
    """
    
    def __init__(self, client: AsyncOpenAI):
        self.client = client
        self.pass_threshold = 0.75
    
    async def evaluate(
        self,
        input_text: str,
        output: str,
        task_description: str
    ) -> EvaluationResult:
        """Evaluate output against multiple criteria"""
        
        # Run all evaluators
        relevance_score = await self._evaluate_relevance(input_text, output, task_description)
        quality_score = await self._evaluate_quality(output, task_description)
        completeness_score = await self._evaluate_completeness(input_text, output)
        length_score = self._evaluate_length(output)
        
        # Aggregate results
        details = {
            "relevance": relevance_score,
            "quality": quality_score,
            "completeness": completeness_score,
            "length": length_score
        }
        
        scores = [details[k]["score"] for k in details]
        average_score = sum(scores) / len(scores)
        passed = all(details[k]["passed"] for k in details)
        
        return EvaluationResult(
            passed=passed,
            average_score=average_score,
            details=details
        )
    
    async def _evaluate_relevance(
        self, 
        input_text: str, 
        output: str,
        task_description: str
    ) -> Dict[str, Any]:
        """Evaluate how relevant the output is to the input"""
        
        prompt = f"""Evaluate the relevance of the output to the given input and task.

Task: {task_description}

Input:
{input_text[:500]}

Output:
{output[:500]}

Rate the relevance on a scale of 0.0 to 1.0, where:
- 1.0 = Perfectly relevant and addresses the task
- 0.5 = Partially relevant
- 0.0 = Not relevant at all

Provide your evaluation in this format:
SCORE: [0.0-1.0]
REASONING: [Brief explanation]"""

        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=200
        )
        
        return self._parse_llm_evaluation(response.choices[0].message.content)
    
    async def _evaluate_quality(self, output: str, task_description: str) -> Dict[str, Any]:
        """Evaluate overall quality and coherence"""
        
        prompt = f"""Evaluate the quality of this output for the given task.

Task: {task_description}

Output:
{output}

Rate the quality on a scale of 0.0 to 1.0 based on:
- Coherence and clarity
- Grammar and style
- Professional presentation
- Logical structure

Provide your evaluation in this format:
SCORE: [0.0-1.0]
REASONING: [Brief explanation]"""

        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=200
        )
        
        return self._parse_llm_evaluation(response.choices[0].message.content)
    
    async def _evaluate_completeness(self, input_text: str, output: str) -> Dict[str, Any]:
        """Evaluate if output addresses all aspects of input"""
        
        prompt = f"""Evaluate if the output completely addresses all aspects of the input.

Input:
{input_text[:500]}

Output:
{output[:500]}

Rate completeness on a scale of 0.0 to 1.0:
- 1.0 = Addresses all aspects thoroughly
- 0.5 = Addresses some aspects
- 0.0 = Misses key aspects

Provide your evaluation in this format:
SCORE: [0.0-1.0]
REASONING: [Brief explanation]"""

        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=200
        )
        
        return self._parse_llm_evaluation(response.choices[0].message.content)
    
    def _evaluate_length(self, output: str) -> Dict[str, Any]:
        """Evaluate if output length is appropriate"""
        word_count = len(output.split())
        
        # Ideal range: 50-500 words
        if 50 <= word_count <= 500:
            score = 1.0
            reasoning = f"Length is appropriate ({word_count} words)"
        elif word_count < 50:
            score = max(0.0, word_count / 50)
            reasoning = f"Output is too short ({word_count} words)"
        else:  # > 500
            score = max(0.0, 1.0 - (word_count - 500) / 500)
            reasoning = f"Output is too long ({word_count} words)"
        
        return {
            "score": score,
            "passed": score >= self.pass_threshold,
            "reasoning": reasoning
        }
    
    def _parse_llm_evaluation(self, content: str) -> Dict[str, Any]:
        """Parse LLM evaluation output"""
        score_match = re.search(r'SCORE:\s*([0-9.]+)', content)
        reasoning_match = re.search(r'REASONING:\s*(.+)', content, re.DOTALL)
        
        score = float(score_match.group(1)) if score_match else 0.5
        reasoning = reasoning_match.group(1).strip() if reasoning_match else "No reasoning provided"
        
        return {
            "score": max(0.0, min(1.0, score)),
            "passed": score >= self.pass_threshold,
            "reasoning": reasoning
        }
