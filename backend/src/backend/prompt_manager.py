from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class PromptVersion(BaseModel):
    """Stores a single version of a prompt with metadata"""
    version: int
    prompt: str
    model: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Optional[Dict[str, Any]] = None


class PromptManager:
    """
    Manages versioning and evolution of prompts.
    Tracks all prompt versions with timestamps and metadata.
    """
    
    def __init__(self, initial_prompt: str, model: str = "gpt-4o-mini"):
        self.versions: List[PromptVersion] = []
        self.current_version = 0
        
        # Initialize with version 0
        self.versions.append(PromptVersion(
            version=0,
            prompt=initial_prompt,
            model=model,
            metadata={"type": "initial"}
        ))
    
    def get_current_prompt(self) -> Dict[str, Any]:
        """Get the current active prompt version"""
        current = self.versions[-1]
        return {
            "version": current.version,
            "prompt": current.prompt,
            "model": current.model,
            "timestamp": current.timestamp.isoformat()
        }
    
    def update_prompt(
        self, 
        new_prompt: str, 
        model: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> PromptVersion:
        """Add a new prompt version"""
        current = self.versions[-1]
        next_version = current.version + 1
        
        new_version = PromptVersion(
            version=next_version,
            prompt=new_prompt,
            model=model or current.model,
            metadata=metadata or {}
        )
        
        self.versions.append(new_version)
        self.current_version = next_version
        
        return new_version
    
    def get_version(self, version_number: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific version"""
        for version in self.versions:
            if version.version == version_number:
                return {
                    "version": version.version,
                    "prompt": version.prompt,
                    "model": version.model,
                    "timestamp": version.timestamp.isoformat(),
                    "metadata": version.metadata
                }
        return None
    
    def get_all_versions(self) -> List[Dict[str, Any]]:
        """Get all prompt versions"""
        return [
            {
                "version": v.version,
                "prompt": v.prompt,
                "model": v.model,
                "timestamp": v.timestamp.isoformat(),
                "metadata": v.metadata
            }
            for v in self.versions
        ]
    
    def rollback(self, version_number: int) -> bool:
        """Rollback to a previous version"""
        target_version = self.get_version(version_number)
        if not target_version:
            return False
        
        self.update_prompt(
            new_prompt=target_version["prompt"],
            model=target_version["model"],
            metadata={"type": "rollback", "from_version": version_number}
        )
        return True
