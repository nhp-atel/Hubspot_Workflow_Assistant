"""Monitoring endpoints for tracking workflow execution and system status."""

from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from ..core import MCPContextManager
from ..storage import ContextStorage, VectorStore, WorkflowRegistry
from ..utils.logging import get_logger

# Create router
monitor_router = APIRouter()

# Initialize components
context_storage = ContextStorage()
vector_store = VectorStore()
workflow_registry = WorkflowRegistry()
logger = get_logger("monitor")


@monitor_router.get("/context/{context_id}")
async def get_context_status(context_id: str) -> Dict[str, Any]:
    """Get detailed status of a specific context."""
    
    logger.info("Context status requested", context_id=context_id)
    
    try:
        # Try to get from active contexts first
        context_manager = MCPContextManager()
        context = context_manager.get_context(context_id)
        
        if not context:
            # Try to load from storage
            context = await context_storage.load_context(context_id)
        
        if not context:
            raise HTTPException(
                status_code=404,
                detail=f"Context {context_id} not found"
            )
        
        # Get workflow definitions
        workflow_defs = await context_storage.get_workflow_definitions(context_id)
        
        # Get workflow metrics from registry
        workflow_metrics = []
        for workflow_def in workflow_defs:
            metrics = await workflow_registry.get_workflow_metrics(workflow_def["workflow_id"])
            if metrics:
                workflow_metrics.append(metrics)
        
        # Compile status
        completed_steps = sum(1 for step in context.plan.steps if step.status.value == "completed")
        total_steps = len(context.plan.steps)
        progress_percentage = (completed_steps / total_steps * 100) if total_steps > 0 else 0
        
        status = {
            "context_id": context.context_id,
            "execution_state": context.workspace.execution_state.value,
            "progress": {
                "percentage": progress_percentage,
                "completed_steps": completed_steps,
                "total_steps": total_steps,
                "current_step": context.workspace.current_step_id
            },
            "problem_statement": context.goals.primary,
            "objectives": {
                "count": len(context.goals.structured_objectives),
                "list": context.goals.structured_objectives,
                "success_criteria": context.goals.success_criteria
            },
            "workflows": {
                "generated": len(context.workspace.generated_workflows),
                "deployed": len([w for w in workflow_defs if w["deployed"]]),
                "active": len([w for w in workflow_defs if w["active"]]),
                "definitions": workflow_defs,
                "metrics": workflow_metrics
            },
            "integrations": {
                "required": [integration.value for integration in context.tools.required_integrations],
                "count": len(context.tools.required_integrations)
            },
            "performance": {
                "total_duration": context.introspection.performance_metrics.total_duration,
                "planning_time": context.introspection.performance_metrics.planning_time,
                "generation_time": context.introspection.performance_metrics.generation_time,
                "complexity_score": context.plan.complexity_score
            },
            "timestamps": {
                "created_at": context.created_at.isoformat(),
                "updated_at": context.updated_at.isoformat()
            },
            "logs": context.introspection.logs[-10:],  # Last 10 log entries
            "feedback": context.introspection.feedback_scores
        }
        
        return status
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get context status", context_id=context_id, error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get context status: {str(e)}"
        )


@monitor_router.get("/contexts")
async def list_contexts(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    execution_state: Optional[str] = Query(None),
    success: Optional[bool] = Query(None),
    created_after: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """List contexts with optional filtering."""
    
    logger.info("Contexts list requested", 
               limit=limit, 
               offset=offset, 
               filters={"execution_state": execution_state, "success": success})
    
    try:
        # Prepare filters
        filters = {}
        if execution_state:
            filters["execution_state"] = execution_state
        if success is not None:
            filters["success"] = success
        if created_after:
            try:
                filters["created_after"] = datetime.fromisoformat(created_after)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid date format for created_after. Use ISO format."
                )
        
        # Get contexts
        contexts = await context_storage.list_contexts(limit=limit, offset=offset, filters=filters)
        
        return {
            "contexts": contexts,
            "count": len(contexts),
            "limit": limit,
            "offset": offset,
            "filters": filters
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to list contexts", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list contexts: {str(e)}"
        )


@monitor_router.get("/workflow/{workflow_id}")
async def get_workflow_metrics(workflow_id: str) -> Dict[str, Any]:
    """Get detailed metrics for a specific workflow."""
    
    logger.info("Workflow metrics requested", workflow_id=workflow_id)
    
    try:
        # Get workflow metrics from registry
        metrics = await workflow_registry.get_workflow_metrics(workflow_id)
        
        if not metrics:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow {workflow_id} not found"
            )
        
        # Get execution history
        execution_history = await workflow_registry.get_execution_history(workflow_id, limit=20)
        
        # Add execution history to metrics
        metrics["execution_history"] = execution_history
        
        # Calculate additional insights
        if execution_history:
            recent_executions = execution_history[:5]  # Last 5
            recent_success_rate = sum(1 for exec in recent_executions if exec.get("success", False)) / len(recent_executions)
            
            metrics["insights"] = {
                "recent_success_rate": recent_success_rate,
                "trend": "improving" if recent_success_rate > metrics.get("success_rate", 0) else "declining",
                "last_execution_ago": _time_ago(execution_history[0].get("started_at")) if execution_history else "Never",
                "most_common_error": _get_most_common_error(execution_history)
            }
        
        return metrics
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get workflow metrics", workflow_id=workflow_id, error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get workflow metrics: {str(e)}"
        )


@monitor_router.get("/workflows")
async def list_workflows(
    context_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """List workflows with optional filtering."""
    
    logger.info("Workflows list requested", context_id=context_id, status=status)
    
    try:
        workflows = await workflow_registry.list_workflows(context_id=context_id, status=status)
        
        return {
            "workflows": workflows,
            "count": len(workflows),
            "filters": {
                "context_id": context_id,
                "status": status
            }
        }
        
    except Exception as e:
        logger.error("Failed to list workflows", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list workflows: {str(e)}"
        )


@monitor_router.get("/analytics")
async def get_system_analytics() -> Dict[str, Any]:
    """Get comprehensive system analytics."""
    
    logger.info("System analytics requested")
    
    try:
        # Get analytics from all storage systems
        storage_analytics = await context_storage.get_analytics()
        vector_stats = await vector_store.get_collection_stats()
        registry_stats = await workflow_registry.get_registry_stats()
        
        # Calculate derived metrics
        analytics = {
            "overview": {
                "total_contexts": storage_analytics.get("total_contexts", 0),
                "successful_contexts": storage_analytics.get("successful_contexts", 0),
                "success_rate": storage_analytics.get("success_rate", 0),
                "total_workflows": registry_stats.get("total_workflows", 0),
                "active_workflows": registry_stats.get("active_workflows", 0),
                "total_executions": registry_stats.get("total_executions", 0)
            },
            "performance": {
                "average_workflows_per_context": storage_analytics.get("average_workflows_per_context", 0),
                "overall_success_rate": registry_stats.get("overall_success_rate", 0),
                "deployment_rate": storage_analytics.get("deployment_rate", 0)
            },
            "learning": {
                "stored_solutions": vector_stats.get("problem_solutions", {}).get("total_documents", 0),
                "template_patterns": vector_stats.get("template_patterns", {}).get("total_documents", 0),
                "execution_patterns": vector_stats.get("execution_patterns", {}).get("total_documents", 0)
            },
            "recent_activity": {
                "contexts_last_week": storage_analytics.get("recent_contexts", 0)
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return analytics
        
    except Exception as e:
        logger.error("Failed to get system analytics", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get system analytics: {str(e)}"
        )


@monitor_router.get("/recommendations/{context_id}")
async def get_recommendations(context_id: str) -> Dict[str, Any]:
    """Get recommendations for improving workflow performance."""
    
    logger.info("Recommendations requested", context_id=context_id)
    
    try:
        # Load context
        context = await context_storage.load_context(context_id)
        
        if not context:
            raise HTTPException(
                status_code=404,
                detail=f"Context {context_id} not found"
            )
        
        # Get similar successful solutions
        similar_problems = await vector_store.find_similar_problems(
            context.goals.primary,
            limit=3
        )
        
        # Get template recommendations
        integrations = [integration.value for integration in context.tools.required_integrations]
        workflow_type = context.workspace.intermediate_data.get("workflow_type", "automation")
        template_recommendations = await vector_store.get_template_recommendations(
            integrations,
            workflow_type,
            context.plan.complexity_score
        )
        
        # Get optimization suggestions if context has execution data
        optimization_suggestions = []
        if context.introspection.performance_metrics.total_duration:
            current_pattern = {
                "workflow_type": workflow_type,
                "integrations": integrations,
                "total_steps": len(context.plan.steps),
                "execution_time": context.introspection.performance_metrics.total_duration
            }
            optimization_suggestions = await vector_store.get_optimization_suggestions(current_pattern)
        
        recommendations = {
            "context_id": context_id,
            "similar_solutions": similar_problems,
            "template_recommendations": template_recommendations,
            "optimization_suggestions": optimization_suggestions,
            "general_recommendations": _generate_general_recommendations(context),
            "generated_at": datetime.utcnow().isoformat()
        }
        
        return recommendations
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get recommendations", context_id=context_id, error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get recommendations: {str(e)}"
        )


def _time_ago(timestamp_str: str) -> str:
    """Calculate time ago from timestamp string."""
    try:
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        now = datetime.utcnow()
        delta = now - timestamp.replace(tzinfo=None)
        
        if delta.days > 0:
            return f"{delta.days} days ago"
        elif delta.seconds > 3600:
            hours = delta.seconds // 3600
            return f"{hours} hours ago"
        elif delta.seconds > 60:
            minutes = delta.seconds // 60
            return f"{minutes} minutes ago"
        else:
            return "Just now"
            
    except Exception:
        return "Unknown"


def _get_most_common_error(execution_history: List[Dict[str, Any]]) -> Optional[str]:
    """Get the most common error from execution history."""
    error_counts = {}
    
    for execution in execution_history:
        error = execution.get("error_message")
        if error:
            error_counts[error] = error_counts.get(error, 0) + 1
    
    if error_counts:
        return max(error_counts, key=error_counts.get)
    
    return None


def _generate_general_recommendations(context) -> List[str]:
    """Generate general recommendations based on context analysis."""
    recommendations = []
    
    # Check complexity
    if context.plan.complexity_score > 7:
        recommendations.append("Consider breaking down the workflow into smaller, more manageable pieces")
    
    # Check integration count
    if len(context.tools.required_integrations) > 3:
        recommendations.append("Multiple integrations detected - ensure proper error handling between systems")
    
    # Check execution performance
    if context.introspection.performance_metrics.total_duration and context.introspection.performance_metrics.total_duration > 300:  # 5 minutes
        recommendations.append("Long execution time detected - consider optimization or parallel processing")
    
    # Check success rate from feedback
    user_rating = context.introspection.feedback_scores.get("user_rating", 0)
    if user_rating < 3:
        recommendations.append("Low user satisfaction - review generated workflows for accuracy")
    
    # Default recommendation if no specific issues
    if not recommendations:
        recommendations.append("Workflow looks good - consider monitoring execution metrics for further optimization")
    
    return recommendations