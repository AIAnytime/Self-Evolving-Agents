from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
from datetime import datetime

from .agent import SelfEvolvingAgent, AgentConfig
from .evaluator import EvaluationResult

app = FastAPI(title="Self-Evolving Agent API", version="1.0.0")

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage for agent instances (per API key)
agent_instances: Dict[str, SelfEvolvingAgent] = {}


class InitializeRequest(BaseModel):
    api_key: str
    model: str = "gpt-4o-mini"
    initial_prompt: str = "You are a helpful assistant that generates concise summaries."


class TaskRequest(BaseModel):
    api_key: str
    task_description: str
    input_text: str
    max_iterations: int = 3
    target_score: float = 0.80


class TaskResponse(BaseModel):
    success: bool
    output: str
    iterations: int
    evaluation_history: List[Dict[str, Any]]
    final_score: float
    prompt_versions: List[Dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    message: str


@app.get("/", response_model=HealthResponse)
async def root():
    """Health check endpoint"""
    return {"status": "healthy", "message": "Self-Evolving Agent API is running"}


@app.post("/initialize")
async def initialize_agent(request: InitializeRequest):
    """Initialize a self-evolving agent with user's API key"""
    try:
        config = AgentConfig(
            api_key=request.api_key,
            model=request.model,
            initial_prompt=request.initial_prompt
        )
        
        agent = SelfEvolvingAgent(config)
        agent_instances[request.api_key] = agent
        
        return {
            "success": True,
            "message": "Agent initialized successfully",
            "model": request.model
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to initialize agent: {str(e)}")


@app.post("/execute", response_model=TaskResponse)
async def execute_task(request: TaskRequest):
    """Execute a task with self-evolving feedback loop"""
    if request.api_key not in agent_instances:
        raise HTTPException(status_code=404, detail="Agent not initialized. Please call /initialize first.")
    
    agent = agent_instances[request.api_key]
    
    try:
        result = await agent.execute_with_evolution(
            task_description=request.task_description,
            input_text=request.input_text,
            max_iterations=request.max_iterations,
            target_score=request.target_score
        )
        
        return TaskResponse(
            success=True,
            output=result["final_output"],
            iterations=result["iterations"],
            evaluation_history=result["evaluation_history"],
            final_score=result["final_score"],
            prompt_versions=result["prompt_versions"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Task execution failed: {str(e)}")


@app.get("/agent-status/{api_key}")
async def get_agent_status(api_key: str):
    """Get the current status and prompt version of an agent"""
    if api_key not in agent_instances:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    agent = agent_instances[api_key]
    current_prompt = agent.prompt_manager.get_current_prompt()
    
    return {
        "initialized": True,
        "current_version": current_prompt["version"],
        "model": agent.config.model,
        "total_versions": len(agent.prompt_manager.versions),
        "current_prompt": current_prompt["prompt"]
    }


@app.delete("/agent/{api_key}")
async def delete_agent(api_key: str):
    """Remove an agent instance"""
    if api_key not in agent_instances:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    del agent_instances[api_key]
    return {"success": True, "message": "Agent removed successfully"}


@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "active_agents": len(agent_instances),
        "timestamp": datetime.utcnow().isoformat()
    }
