"""Context storage implementation using PostgreSQL/SQLAlchemy."""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Text, DateTime, Boolean, Integer, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError

from ..core import MCPContext
from ..utils.config import get_settings
from ..utils.logging import LoggerMixin

Base = declarative_base()


class ContextRecord(Base):
    """SQLAlchemy model for MCP context storage."""
    
    __tablename__ = "mcp_contexts"
    
    context_id = Column(String(255), primary_key=True)
    version = Column(String(50), nullable=False)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)
    
    # Context data
    problem_statement = Column(Text, nullable=False)
    execution_state = Column(String(50), nullable=False)
    context_data = Column(JSON, nullable=False)  # Full context JSON
    
    # Searchable fields
    objectives_count = Column(Integer, default=0)
    workflows_generated = Column(Integer, default=0)
    success = Column(Boolean, default=False)
    
    # Metadata
    tags = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)


class WorkflowRecord(Base):
    """SQLAlchemy model for workflow definitions."""
    
    __tablename__ = "workflow_definitions"
    
    workflow_id = Column(String(255), primary_key=True)
    context_id = Column(String(255), nullable=False)
    name = Column(String(500), nullable=False)
    template_used = Column(String(255))
    created_at = Column(DateTime, nullable=False)
    
    # Workflow data
    json_definition = Column(JSON, nullable=False)
    deployed = Column(Boolean, default=False)
    deployment_url = Column(String(1000))
    n8n_workflow_id = Column(String(255))
    
    # Status
    active = Column(Boolean, default=False)
    last_executed = Column(DateTime)
    execution_count = Column(Integer, default=0)


class ContextStorage(LoggerMixin):
    """Storage manager for MCP contexts and workflows."""
    
    def __init__(self, database_url: Optional[str] = None):
        """Initialize context storage.
        
        Args:
            database_url: Database connection URL
        """
        settings = get_settings()
        self.database_url = database_url or settings.database_url
        
        # Create engine
        self.engine = create_engine(self.database_url, echo=False)
        
        # Create tables
        Base.metadata.create_all(self.engine)
        
        # Create session factory
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        self.logger.info("Context storage initialized", database_url=self.database_url)
    
    def get_session(self) -> Session:
        """Get database session."""
        return self.SessionLocal()
    
    async def save_context(self, context: MCPContext) -> bool:
        """Save MCP context to database."""
        
        try:
            session = self.get_session()
            
            # Check if context exists
            existing = session.query(ContextRecord).filter(
                ContextRecord.context_id == context.context_id
            ).first()
            
            if existing:
                # Update existing context
                existing.updated_at = datetime.utcnow()
                existing.execution_state = context.workspace.execution_state.value
                existing.context_data = context.model_dump()
                existing.objectives_count = len(context.goals.structured_objectives)
                existing.workflows_generated = len(context.workspace.generated_workflows)
                existing.success = context.workspace.execution_state.value == "completed"
                
                self.logger.info("Context updated", context_id=context.context_id)
                
            else:
                # Create new context record
                context_record = ContextRecord(
                    context_id=context.context_id,
                    version=context.version,
                    created_at=context.created_at,
                    updated_at=context.updated_at,
                    problem_statement=context.goals.primary,
                    execution_state=context.workspace.execution_state.value,
                    context_data=context.model_dump(),
                    objectives_count=len(context.goals.structured_objectives),
                    workflows_generated=len(context.workspace.generated_workflows),
                    success=context.workspace.execution_state.value == "completed"
                )
                
                session.add(context_record)
                self.logger.info("Context created", context_id=context.context_id)
            
            # Save workflow definitions
            for workflow in context.workspace.generated_workflows:
                await self._save_workflow_definition(session, workflow, context.context_id)
            
            session.commit()
            session.close()
            
            return True
            
        except SQLAlchemyError as e:
            self.logger.error("Failed to save context", context_id=context.context_id, error=str(e))
            if 'session' in locals():
                session.rollback()
                session.close()
            return False
    
    async def load_context(self, context_id: str) -> Optional[MCPContext]:
        """Load MCP context from database."""
        
        try:
            session = self.get_session()
            
            context_record = session.query(ContextRecord).filter(
                ContextRecord.context_id == context_id
            ).first()
            
            session.close()
            
            if not context_record:
                self.logger.warning("Context not found", context_id=context_id)
                return None
            
            # Reconstruct context from stored data
            context = MCPContext.model_validate(context_record.context_data)
            
            self.logger.info("Context loaded", context_id=context_id)
            return context
            
        except Exception as e:
            self.logger.error("Failed to load context", context_id=context_id, error=str(e))
            return None
    
    async def list_contexts(self, limit: int = 100, offset: int = 0, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """List stored contexts with optional filters."""
        
        try:
            session = self.get_session()
            
            query = session.query(ContextRecord)
            
            # Apply filters
            if filters:
                if filters.get("execution_state"):
                    query = query.filter(ContextRecord.execution_state == filters["execution_state"])
                
                if filters.get("success") is not None:
                    query = query.filter(ContextRecord.success == filters["success"])
                
                if filters.get("created_after"):
                    query = query.filter(ContextRecord.created_at >= filters["created_after"])
                
                if filters.get("problem_contains"):
                    query = query.filter(ContextRecord.problem_statement.contains(filters["problem_contains"]))
            
            # Apply pagination
            contexts = query.order_by(ContextRecord.created_at.desc()).limit(limit).offset(offset).all()
            
            session.close()
            
            # Convert to summary format
            context_summaries = []
            for context_record in contexts:
                context_summaries.append({
                    "context_id": context_record.context_id,
                    "problem_statement": context_record.problem_statement[:200] + "..." if len(context_record.problem_statement) > 200 else context_record.problem_statement,
                    "execution_state": context_record.execution_state,
                    "objectives_count": context_record.objectives_count,
                    "workflows_generated": context_record.workflows_generated,
                    "success": context_record.success,
                    "created_at": context_record.created_at.isoformat(),
                    "updated_at": context_record.updated_at.isoformat()
                })
            
            self.logger.info("Listed contexts", count=len(context_summaries), filters=filters)
            return context_summaries
            
        except Exception as e:
            self.logger.error("Failed to list contexts", error=str(e))
            return []
    
    async def delete_context(self, context_id: str) -> bool:
        """Delete context and associated workflows."""
        
        try:
            session = self.get_session()
            
            # Delete context record
            deleted_contexts = session.query(ContextRecord).filter(
                ContextRecord.context_id == context_id
            ).delete()
            
            # Delete associated workflow records
            deleted_workflows = session.query(WorkflowRecord).filter(
                WorkflowRecord.context_id == context_id
            ).delete()
            
            session.commit()
            session.close()
            
            if deleted_contexts > 0:
                self.logger.info("Context deleted", 
                               context_id=context_id, 
                               workflows_deleted=deleted_workflows)
                return True
            else:
                self.logger.warning("Context not found for deletion", context_id=context_id)
                return False
            
        except Exception as e:
            self.logger.error("Failed to delete context", context_id=context_id, error=str(e))
            if 'session' in locals():
                session.rollback()
                session.close()
            return False
    
    async def _save_workflow_definition(self, session: Session, workflow_def, context_id: str) -> None:
        """Save workflow definition to database."""
        
        # Check if workflow exists
        existing = session.query(WorkflowRecord).filter(
            WorkflowRecord.workflow_id == workflow_def.workflow_id
        ).first()
        
        if existing:
            # Update existing workflow
            existing.name = workflow_def.name
            existing.json_definition = workflow_def.json_definition
            existing.deployed = workflow_def.deployed
            existing.deployment_url = workflow_def.deployment_url
        else:
            # Create new workflow record
            workflow_record = WorkflowRecord(
                workflow_id=workflow_def.workflow_id,
                context_id=context_id,
                name=workflow_def.name,
                template_used=workflow_def.template_used,
                created_at=workflow_def.created_at,
                json_definition=workflow_def.json_definition,
                deployed=workflow_def.deployed,
                deployment_url=workflow_def.deployment_url
            )
            
            session.add(workflow_record)
    
    async def get_workflow_definitions(self, context_id: str) -> List[Dict[str, Any]]:
        """Get workflow definitions for a context."""
        
        try:
            session = self.get_session()
            
            workflows = session.query(WorkflowRecord).filter(
                WorkflowRecord.context_id == context_id
            ).all()
            
            session.close()
            
            workflow_defs = []
            for workflow in workflows:
                workflow_defs.append({
                    "workflow_id": workflow.workflow_id,
                    "name": workflow.name,
                    "template_used": workflow.template_used,
                    "deployed": workflow.deployed,
                    "deployment_url": workflow.deployment_url,
                    "n8n_workflow_id": workflow.n8n_workflow_id,
                    "active": workflow.active,
                    "created_at": workflow.created_at.isoformat(),
                    "execution_count": workflow.execution_count
                })
            
            return workflow_defs
            
        except Exception as e:
            self.logger.error("Failed to get workflow definitions", context_id=context_id, error=str(e))
            return []
    
    async def update_workflow_status(self, workflow_id: str, deployed: bool = None, active: bool = None, n8n_workflow_id: str = None) -> bool:
        """Update workflow deployment status."""
        
        try:
            session = self.get_session()
            
            workflow = session.query(WorkflowRecord).filter(
                WorkflowRecord.workflow_id == workflow_id
            ).first()
            
            if not workflow:
                session.close()
                return False
            
            # Update fields if provided
            if deployed is not None:
                workflow.deployed = deployed
            
            if active is not None:
                workflow.active = active
            
            if n8n_workflow_id is not None:
                workflow.n8n_workflow_id = n8n_workflow_id
            
            session.commit()
            session.close()
            
            self.logger.info("Workflow status updated", workflow_id=workflow_id)
            return True
            
        except Exception as e:
            self.logger.error("Failed to update workflow status", workflow_id=workflow_id, error=str(e))
            if 'session' in locals():
                session.rollback() 
                session.close()
            return False
    
    async def get_analytics(self) -> Dict[str, Any]:
        """Get analytics data about stored contexts and workflows."""
        
        try:
            session = self.get_session()
            
            # Context analytics
            total_contexts = session.query(ContextRecord).count()
            successful_contexts = session.query(ContextRecord).filter(ContextRecord.success == True).count()
            total_workflows = session.query(WorkflowRecord).count()
            deployed_workflows = session.query(WorkflowRecord).filter(WorkflowRecord.deployed == True).count()
            
            # Recent activity (last 7 days)
            from sqlalchemy import func
            recent_date = datetime.utcnow().replace(day=datetime.utcnow().day - 7)
            recent_contexts = session.query(ContextRecord).filter(ContextRecord.created_at >= recent_date).count()
            
            session.close()
            
            analytics = {
                "total_contexts": total_contexts,
                "successful_contexts": successful_contexts,
                "success_rate": (successful_contexts / total_contexts * 100) if total_contexts > 0 else 0,
                "total_workflows": total_workflows,
                "deployed_workflows": deployed_workflows,
                "deployment_rate": (deployed_workflows / total_workflows * 100) if total_workflows > 0 else 0,
                "recent_contexts": recent_contexts,
                "average_workflows_per_context": (total_workflows / total_contexts) if total_contexts > 0 else 0
            }
            
            return analytics
            
        except Exception as e:
            self.logger.error("Failed to get analytics", error=str(e))
            return {}