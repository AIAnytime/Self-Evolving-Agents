from typing import Dict, List, Any, Optional
from pydantic import BaseModel
from openai import AsyncOpenAI
import json
from datetime import datetime

from .prompt_manager import PromptManager
from .evaluator import Evaluator, EvaluationResult


class AgentConfig(BaseModel):
    api_key: str
    model: str = "gpt-4o-mini"
    initial_prompt: str = "You are a helpful assistant."
    temperature: float = 0.7
    max_tokens: int = 2000


class SelfEvolvingAgent:
    """
    Self-evolving agent that improves through feedback loops.
    
    Architecture:
    1. Execute task with current prompt
    2. Evaluate output with multiple criteria
    3. If below threshold, generate improved prompt
    4. Repeat until target achieved or max iterations reached
    """
    
    def __init__(self, config: AgentConfig):
        self.config = config
        self.client = AsyncOpenAI(api_key=config.api_key)
        self.prompt_manager = PromptManager(config.initial_prompt, config.model)
        self.evaluator = Evaluator(self.client)
        self.execution_history: List[Dict[str, Any]] = []
    
    async def execute_task(self, task_description: str, input_text: str) -> str:
        """Execute a single task with current prompt"""
        current_prompt = self.prompt_manager.get_current_prompt()
        
        messages = [
            {"role": "system", "content": current_prompt["prompt"]},
            {"role": "user", "content": f"{task_description}\n\nInput:\n{input_text}"}
        ]
        
        response = await self.client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens
        )
        
        return response.choices[0].message.content
    
    async def improve_prompt(
        self, 
        current_prompt: str, 
        task_description: str,
        input_text: str,
        output: str, 
        evaluation: EvaluationResult
    ) -> str:
        """Use meta-prompting to generate an improved prompt"""
        
        feedback_summary = "\n".join([
            f"- {criterion}: Score {eval_data['score']:.2f} ({'PASS' if eval_data['passed'] else 'FAIL'})"
            + (f"\n  Reason: {eval_data['reasoning']}" if eval_data.get('reasoning') else "")
            for criterion, eval_data in evaluation.details.items()
        ])
        
        meta_prompt = f"""You are a prompt optimization expert. Your task is to improve a system prompt based on performance feedback.

Current Prompt:
{current_prompt}

Task Description:
{task_description}

Input Text:
{input_text[:500]}...

Generated Output:
{output[:500]}...

Evaluation Results:
Average Score: {evaluation.average_score:.2f}
Overall Pass: {evaluation.passed}

Detailed Feedback:
{feedback_summary}

Instructions:
1. Analyze why the current prompt led to suboptimal results
2. Generate an improved system prompt that addresses the identified issues
3. Make the prompt more specific, detailed, and actionable
4. Focus on the failing criteria
5. Keep the core task intact but add constraints and guidelines

Return ONLY the improved system prompt, nothing else."""

        response = await self.client.chat.completions.create(
            model=self.config.model,
            messages=[{"role": "user", "content": meta_prompt}],
            temperature=0.3,  # Lower temperature for more consistent improvements
            max_tokens=1000
        )
        
        return response.choices[0].message.content.strip()
    
    async def execute_with_evolution(
        self,
        task_description: str,
        input_text: str,
        max_iterations: int = 3,
        target_score: float = 0.8
    ) -> Dict[str, Any]:
        """
        Execute task with self-evolution loop.
        
        Returns:
            Dictionary containing final output, iterations, and evolution history
        """
        iteration = 0
        evaluation_history = []
        
        while iteration < max_iterations:
            iteration += 1
            
            # Execute task
            output = await self.execute_task(task_description, input_text)
            
            # Evaluate output
            evaluation = await self.evaluator.evaluate(
                input_text=input_text,
                output=output,
                task_description=task_description
            )
            
            # Record history
            current_prompt_info = self.prompt_manager.get_current_prompt()
            evaluation_history.append({
                "iteration": iteration,
                "output": output,
                "score": evaluation.average_score,
                "passed": evaluation.passed,
                "details": evaluation.details,
                "prompt_version": current_prompt_info["version"]
            })
            
            # Check if target achieved
            if evaluation.passed and evaluation.average_score >= target_score:
                break
            
            # If not last iteration, improve prompt
            if iteration < max_iterations:
                improved_prompt = await self.improve_prompt(
                    current_prompt=current_prompt_info["prompt"],
                    task_description=task_description,
                    input_text=input_text,
                    output=output,
                    evaluation=evaluation
                )
                
                self.prompt_manager.update_prompt(
                    new_prompt=improved_prompt,
                    metadata={
                        "iteration": iteration,
                        "previous_score": evaluation.average_score,
                        "task": task_description
                    }
                )
        
        # Get final results
        final_evaluation = evaluation_history[-1]
        
        return {
            "final_output": final_evaluation["output"],
            "iterations": iteration,
            "evaluation_history": evaluation_history,
            "final_score": final_evaluation["score"],
            "prompt_versions": self.prompt_manager.get_all_versions()
        }
