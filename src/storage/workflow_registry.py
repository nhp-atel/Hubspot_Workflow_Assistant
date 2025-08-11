"""Workflow registry for tracking deployed workflows and their status."""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from ..utils.logging import LoggerMixin


class WorkflowRegistry(LoggerMixin):
    """Registry for tracking deployed workflows and their execution status."""
    
    def __init__(self):
        """Initialize workflow registry."""
        # In-memory registry - in production this would use database or cache
        self._workflows: Dict[str, Dict[str, Any]] = {}
        self._executions: Dict[str, List[Dict[str, Any]]] = {}
        
        self.logger.info("Workflow registry initialized")
    
    async def register_workflow(self, workflow_id: str, workflow_data: Dict[str, Any]) -> bool:
        """Register a deployed workflow."""
        
        try:
            registration_data = {
                "workflow_id": workflow_id,
                "name": workflow_data.get("name"),
                "context_id": workflow_data.get("context_id"),
                "n8n_workflow_id": workflow_data.get("n8n_workflow_id"),
                "template_used": workflow_data.get("template_used"),
                "deployment_url": workflow_data.get("deployment_url"),
                "registered_at": datetime.utcnow().isoformat(),
                "status": "active",
                "execution_count": 0,
                "last_execution": None,
                "success_rate": 0.0,
                "average_duration": 0.0,
                "integrations": workflow_data.get("integrations", []),
                "webhook_endpoints": self._extract_webhook_endpoints(workflow_data),
                "monitoring": {
                    "enabled": True,
                    "alert_on_failure": True,
                    "performance_tracking": True
                }
            }
            
            self._workflows[workflow_id] = registration_data
            self._executions[workflow_id] = []
            
            self.logger.info("Workflow registered", 
                           workflow_id=workflow_id,
                           name=workflow_data.get("name"))
            
            return True
            
        except Exception as e:
            self.logger.error("Failed to register workflow", 
                            workflow_id=workflow_id, 
                            error=str(e))
            return False
    
    async def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow information by ID."""
        
        workflow_data = self._workflows.get(workflow_id)
        
        if workflow_data:
            # Add recent execution data
            recent_executions = self._executions.get(workflow_id, [])[-10:]  # Last 10 executions
            workflow_data["recent_executions"] = recent_executions
            
            self.logger.info("Workflow retrieved", workflow_id=workflow_id)
        else:
            self.logger.warning("Workflow not found", workflow_id=workflow_id)
        
        return workflow_data
    
    async def list_workflows(self, context_id: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """List workflows with optional filters."""
        
        workflows = []
        
        for workflow_id, workflow_data in self._workflows.items():
            # Apply filters
            if context_id and workflow_data.get("context_id") != context_id:
                continue
            
            if status and workflow_data.get("status") != status:
                continue
            
            # Create summary
            workflow_summary = {
                "workflow_id": workflow_id,
                "name": workflow_data.get("name"),
                "context_id": workflow_data.get("context_id"),
                "status": workflow_data.get("status"),
                "execution_count": workflow_data.get("execution_count", 0),
                "success_rate": workflow_data.get("success_rate", 0.0),
                "last_execution": workflow_data.get("last_execution"),
                "registered_at": workflow_data.get("registered_at"),
                "deployment_url": workflow_data.get("deployment_url")
            }
            
            workflows.append(workflow_summary)
        
        # Sort by registration date (newest first)
        workflows.sort(key=lambda x: x.get("registered_at", ""), reverse=True)
        
        self.logger.info("Listed workflows", 
                        count=len(workflows), 
                        context_id=context_id, 
                        status=status)
        
        return workflows
    
    async def record_execution(self, workflow_id: str, execution_data: Dict[str, Any]) -> bool:
        """Record workflow execution data."""
        
        try:
            if workflow_id not in self._workflows:
                self.logger.warning("Attempting to record execution for unregistered workflow", 
                                  workflow_id=workflow_id)
                return False
            
            # Prepare execution record
            execution_record = {
                "execution_id": execution_data.get("execution_id"),
                "started_at": execution_data.get("started_at", datetime.utcnow().isoformat()),
                "completed_at": execution_data.get("completed_at"),
                "status": execution_data.get("status", "unknown"),
                "success": execution_data.get("success", False),
                "duration": execution_data.get("duration", 0),
                "input_data": execution_data.get("input_data", {}),
                "output_data": execution_data.get("output_data", {}),
                "error_message": execution_data.get("error_message"),
                "step_results": execution_data.get("step_results", [])
            }
            
            # Add to executions list
            if workflow_id not in self._executions:
                self._executions[workflow_id] = []
            
            self._executions[workflow_id].append(execution_record)
            
            # Update workflow statistics
            await self._update_workflow_stats(workflow_id)
            
            self.logger.info("Execution recorded", 
                           workflow_id=workflow_id,
                           execution_id=execution_record["execution_id"],
                           success=execution_record["success"])
            
            return True
            
        except Exception as e:
            self.logger.error("Failed to record execution", 
                            workflow_id=workflow_id, 
                            error=str(e))
            return False
    
    async def _update_workflow_stats(self, workflow_id: str) -> None:
        """Update workflow statistics based on execution history."""
        
        workflow_data = self._workflows.get(workflow_id)
        executions = self._executions.get(workflow_id, [])
        
        if not workflow_data or not executions:
            return
        
        # Calculate statistics
        total_executions = len(executions)
        successful_executions = sum(1 for exec in executions if exec.get("success", False))
        success_rate = (successful_executions / total_executions) if total_executions > 0 else 0.0
        
        # Calculate average duration (only for successful executions)
        successful_durations = [exec.get("duration", 0) for exec in executions if exec.get("success", False) and exec.get("duration")]
        average_duration = sum(successful_durations) / len(successful_durations) if successful_durations else 0.0
        
        # Find last execution
        last_execution = max(executions, key=lambda x: x.get("started_at", "")) if executions else None
        
        # Update workflow data
        workflow_data.update({
            "execution_count": total_executions,
            "success_rate": success_rate,
            "average_duration": average_duration,
            "last_execution": last_execution.get("started_at") if last_execution else None,
            "last_execution_success": last_execution.get("success", False) if last_execution else False
        })
    
    async def get_execution_history(self, workflow_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get execution history for a workflow."""
        
        executions = self._executions.get(workflow_id, [])
        
        # Sort by start time (newest first) and limit
        sorted_executions = sorted(
            executions, 
            key=lambda x: x.get("started_at", ""), 
            reverse=True
        )[:limit]
        
        self.logger.info("Retrieved execution history", 
                        workflow_id=workflow_id, 
                        count=len(sorted_executions))
        
        return sorted_executions
    
    async def get_workflow_metrics(self, workflow_id: str) -> Dict[str, Any]:
        """Get detailed metrics for a workflow."""
        
        workflow_data = self._workflows.get(workflow_id)
        executions = self._executions.get(workflow_id, [])
        
        if not workflow_data:
            return {}
        
        # Calculate detailed metrics
        total_executions = len(executions)
        successful_executions = sum(1 for exec in executions if exec.get("success", False))
        failed_executions = total_executions - successful_executions
        
        # Calculate durations
        all_durations = [exec.get("duration", 0) for exec in executions if exec.get("duration")]
        min_duration = min(all_durations) if all_durations else 0
        max_duration = max(all_durations) if all_durations else 0
        avg_duration = sum(all_durations) / len(all_durations) if all_durations else 0
        
        # Recent performance (last 10 executions)
        recent_executions = executions[-10:] if executions else []
        recent_success_rate = (sum(1 for exec in recent_executions if exec.get("success", False)) / len(recent_executions)) if recent_executions else 0
        
        # Error analysis
        error_messages = [exec.get("error_message") for exec in executions if exec.get("error_message")]
        common_errors = {}
        for error in error_messages:
            common_errors[error] = common_errors.get(error, 0) + 1
        
        metrics = {
            "workflow_id": workflow_id,
            "name": workflow_data.get("name"),
            "total_executions": total_executions,
            "successful_executions": successful_executions,
            "failed_executions": failed_executions,
            "success_rate": workflow_data.get("success_rate", 0.0),
            "recent_success_rate": recent_success_rate,
            "duration_metrics": {
                "min_duration": min_duration,
                "max_duration": max_duration,
                "avg_duration": avg_duration
            },
            "last_execution": workflow_data.get("last_execution"),
            "last_execution_success": workflow_data.get("last_execution_success", False),
            "common_errors": dict(sorted(common_errors.items(), key=lambda x: x[1], reverse=True)[:5]),
            "status": workflow_data.get("status"),
            "registered_at": workflow_data.get("registered_at")
        }
        
        return metrics
    
    async def update_workflow_status(self, workflow_id: str, status: str) -> bool:
        """Update workflow status."""
        
        try:
            if workflow_id not in self._workflows:
                return False
            
            self._workflows[workflow_id]["status"] = status
            self._workflows[workflow_id]["status_updated_at"] = datetime.utcnow().isoformat()
            
            self.logger.info("Workflow status updated", 
                           workflow_id=workflow_id, 
                           status=status)
            
            return True
            
        except Exception as e:
            self.logger.error("Failed to update workflow status", 
                            workflow_id=workflow_id, 
                            error=str(e))
            return False
    
    async def deregister_workflow(self, workflow_id: str) -> bool:
        """Remove workflow from registry."""
        
        try:
            if workflow_id in self._workflows:
                del self._workflows[workflow_id]
            
            if workflow_id in self._executions:
                del self._executions[workflow_id]
            
            self.logger.info("Workflow deregistered", workflow_id=workflow_id)
            return True
            
        except Exception as e:
            self.logger.error("Failed to deregister workflow", 
                            workflow_id=workflow_id, 
                            error=str(e))
            return False
    
    def _extract_webhook_endpoints(self, workflow_data: Dict[str, Any]) -> List[str]:
        """Extract webhook endpoints from workflow definition."""
        
        endpoints = []
        
        try:
            json_definition = workflow_data.get("json_definition", {})
            nodes = json_definition.get("nodes", [])
            
            for node in nodes:
                if node.get("type") == "n8n-nodes-base.webhook":
                    path = node.get("parameters", {}).get("path")
                    if path:
                        endpoints.append(f"/webhook/{path}")
            
        except Exception as e:
            self.logger.warning("Failed to extract webhook endpoints", error=str(e))
        
        return endpoints
    
    async def get_registry_stats(self) -> Dict[str, Any]:
        """Get registry statistics."""
        
        total_workflows = len(self._workflows)
        active_workflows = sum(1 for w in self._workflows.values() if w.get("status") == "active")
        total_executions = sum(len(execs) for execs in self._executions.values())
        
        # Success rate across all workflows
        all_executions = []
        for execs in self._executions.values():
            all_executions.extend(execs)
        
        successful_executions = sum(1 for exec in all_executions if exec.get("success", False))
        overall_success_rate = (successful_executions / len(all_executions)) if all_executions else 0.0
        
        return {
            "total_workflows": total_workflows,
            "active_workflows": active_workflows,
            "inactive_workflows": total_workflows - active_workflows,
            "total_executions": total_executions,
            "successful_executions": successful_executions,
            "overall_success_rate": overall_success_rate,
            "average_executions_per_workflow": total_executions / total_workflows if total_workflows > 0 else 0
        }