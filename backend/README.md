# Self-Evolving Agent Backend

FastAPI-based backend for self-evolving AI agents with feedback loops.

## Features

- Self-evolving agent implementation with feedback loops
- Multi-criteria evaluation system
- Prompt versioning and management
- RESTful API for agent operations
- LangGraph integration for orchestration

## Setup

1. Install dependencies:
```bash
uv sync
```

2. Run the server:
```bash
uv run python run.py
```

The API will be available at `http://localhost:8000`

## API Endpoints

### POST /initialize
Initialize a new agent with API key
```json
{
  "api_key": "your-openai-key",
  "model": "gpt-4o-mini",
  "initial_prompt": "You are a helpful assistant."
}
```

### POST /execute
Execute a task with self-evolution
```json
{
  "api_key": "your-openai-key",
  "task_description": "Summarize the following text",
  "input_text": "Your text here...",
  "max_iterations": 3
}
```

### GET /agent-status/{api_key}
Get current agent status and prompt version

### DELETE /agent/{api_key}
Remove an agent instance

### GET /health
Health check endpoint

## Architecture

- **Agent**: Core self-evolving logic
- **Evaluator**: Multi-criteria evaluation (relevance, quality, completeness, length)
- **PromptManager**: Version control for prompts
- **Main**: FastAPI application with CORS support
