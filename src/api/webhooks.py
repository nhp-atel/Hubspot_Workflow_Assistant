"""Webhook endpoints for workflow generation and triggering."""

from fastapi import APIRouter, HTTPException, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict, Any, Optional
import asyncio
from datetime import datetime

from ..core import ProblemStatementRequest, WorkflowGenerationResponse, MCPContextManager
from ..agents import SupervisorAgent
from ..workflows import WorkflowGenerator, N8nClient, TemplateManager
from ..storage import ContextStorage, VectorStore, WorkflowRegistry
from ..utils.logging import get_logger

# Create router
webhook_router = APIRouter()

# Initialize components
supervisor = SupervisorAgent()
workflow_generator = WorkflowGenerator()
context_storage = ContextStorage()
vector_store = VectorStore()
workflow_registry = WorkflowRegistry()
logger = get_logger("webhooks")


@webhook_router.post("/generate", response_model=WorkflowGenerationResponse)
async def generate_workflow(
    request: ProblemStatementRequest,
    background_tasks: BackgroundTasks
) -> WorkflowGenerationResponse:
    """Generate workflows from natural language problem statement."""
    
    logger.info("Workflow generation requested", 
               problem_statement=request.problem_statement[:100])
    
    try:
        # Execute the multi-agent workflow
        result = await supervisor.create_and_execute_workflow(request)
        
        if not result["success"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": result["error"],
                    "context_id": result.get("context_id"),
                    "execution_state": result.get("execution_state")
                }
            )
        
        # Schedule background tasks
        background_tasks.add_task(
            _store_context_and_patterns,
            result["context_id"],
            request.problem_statement,
            result["result"]
        )
        
        # Generate response
        workflows_generated = result.get("workflows_generated", 0)
        context_summary = result.get("context_summary", {})
        
        response = WorkflowGenerationResponse(
            context_id=result["context_id"],
            success=True,
            message=f"Successfully generated {workflows_generated} workflows",
            workflows_generated=workflows_generated,
            execution_state=result["execution_state"],
            estimated_completion="2-5 minutes",
            workflow_urls=[]  # Will be populated after deployment
        )
        
        logger.info("Workflow generation completed successfully",
                   context_id=result["context_id"],
                   workflows_generated=workflows_generated)
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Workflow generation failed", error=str(e))
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Workflow generation failed",
                "message": str(e)
            }
        )


@webhook_router.post("/deploy/{context_id}")
async def deploy_workflows(
    context_id: str,
    activate: bool = False,
    background_tasks: BackgroundTasks = None
) -> Dict[str, Any]:
    """Deploy generated workflows to n8n."""
    
    logger.info("Workflow deployment requested", 
               context_id=context_id, 
               activate=activate)
    
    try:
        # Load context
        context_manager = MCPContextManager()
        context = context_manager.get_context(context_id)
        
        if not context:
            raise HTTPException(
                status_code=404,
                detail=f"Context {context_id} not found"
            )
        
        if not context.workspace.generated_workflows:
            raise HTTPException(
                status_code=400,
                detail="No workflows available for deployment"
            )
        
        # Deploy workflows
        n8n_client = N8nClient()
        deployed_workflows = await workflow_generator.deploy_workflows(
            context.workspace.generated_workflows,
            activate=activate
        )
        
        # Register deployed workflows
        for i, deployed_workflow in enumerate(deployed_workflows):
            workflow_def = context.workspace.generated_workflows[i]
            await workflow_registry.register_workflow(
                workflow_def.workflow_id,
                {
                    "name": workflow_def.name,
                    "context_id": context_id,
                    "n8n_workflow_id": deployed_workflow.get("id"),
                    "template_used": workflow_def.template_used,
                    "deployment_url": f"{n8n_client.base_url}/workflow/{deployed_workflow.get('id')}",
                    "json_definition": workflow_def.json_definition,
                    "integrations": [integration.value for integration in context.tools.required_integrations]
                }
            )
        
        # Update storage
        if background_tasks:
            background_tasks.add_task(context_storage.save_context, context)
        
        workflow_urls = [
            f"{n8n_client.base_url}/workflow/{wf.get('id')}"
            for wf in deployed_workflows
        ]
        
        logger.info("Workflows deployed successfully",
                   context_id=context_id,
                   deployed_count=len(deployed_workflows),
                   activated=activate)
        
        return {
            "success": True,
            "message": f"Successfully deployed {len(deployed_workflows)} workflows",
            "context_id": context_id,
            "deployed_workflows": len(deployed_workflows),
            "activated": activate,
            "workflow_urls": workflow_urls,
            "n8n_workflow_ids": [wf.get("id") for wf in deployed_workflows]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Workflow deployment failed", 
                    context_id=context_id, 
                    error=str(e))
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Workflow deployment failed",
                "message": str(e)
            }
        )


@webhook_router.post("/trigger/{workflow_id}")
async def trigger_workflow(
    workflow_id: str,
    request: Request,
    background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    """Trigger a deployed workflow execution."""
    
    logger.info("Workflow trigger requested", workflow_id=workflow_id)
    
    try:
        # Get request data
        request_data = await request.json() if request.headers.get("content-type") == "application/json" else {}
        
        # Get workflow from registry
        workflow_data = await workflow_registry.get_workflow(workflow_id)
        
        if not workflow_data:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow {workflow_id} not found in registry"
            )
        
        n8n_workflow_id = workflow_data.get("n8n_workflow_id")
        if not n8n_workflow_id:
            raise HTTPException(
                status_code=400,
                detail="Workflow not deployed to n8n"
            )
        
        # Execute workflow in n8n
        n8n_client = N8nClient()
        
        async with n8n_client:
            execution_result = await n8n_client.execute_workflow(
                n8n_workflow_id,
                request_data
            )
        
        # Record execution
        execution_data = {
            "execution_id": execution_result.get("id"),
            "started_at": datetime.utcnow().isoformat(),
            "status": "completed" if execution_result.get("finished") else "running",
            "success": not execution_result.get("error"),
            "input_data": request_data,
            "output_data": execution_result.get("data"),
            "error_message": execution_result.get("error")
        }
        
        background_tasks.add_task(
            workflow_registry.record_execution,
            workflow_id,
            execution_data
        )
        
        logger.info("Workflow triggered successfully",
                   workflow_id=workflow_id,
                   n8n_execution_id=execution_result.get("id"))
        
        return {
            "success": True,
            "message": "Workflow triggered successfully",
            "workflow_id": workflow_id,
            "n8n_workflow_id": n8n_workflow_id,
            "execution_id": execution_result.get("id"),
            "status": execution_data["status"],
            "execution_url": f"{n8n_client.base_url}/execution/{execution_result.get('id')}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Workflow trigger failed", 
                    workflow_id=workflow_id, 
                    error=str(e))
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Workflow trigger failed",
                "message": str(e)
            }
        )


@webhook_router.post("/feedback/{context_id}")
async def submit_feedback(
    context_id: str,
    feedback_data: Dict[str, Any],
    background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    """Submit feedback on workflow generation results."""
    
    logger.info("Feedback submitted", context_id=context_id)
    
    try:
        # Load context
        context_manager = MCPContextManager()
        context = context_manager.get_context(context_id)
        
        if not context:
            raise HTTPException(
                status_code=404,
                detail=f"Context {context_id} not found"
            )
        
        # Process feedback
        rating = feedback_data.get("rating", 0)  # 1-5 scale
        comments = feedback_data.get("comments", "")
        successful = feedback_data.get("successful", True)
        
        # Update context with feedback
        context.introspection.feedback_scores["user_rating"] = rating
        context.introspection.feedback_scores["user_comments"] = comments
        context.introspection.feedback_scores["user_success"] = successful
        
        # Store learning patterns in background
        background_tasks.add_task(
            _process_feedback_for_learning,
            context,
            feedback_data
        )
        
        logger.info("Feedback processed successfully",
                   context_id=context_id,
                   rating=rating,
                   successful=successful)
        
        return {
            "success": True,
            "message": "Feedback submitted successfully",
            "context_id": context_id,
            "thank_you": "Your feedback helps improve the system!"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Feedback submission failed", 
                    context_id=context_id, 
                    error=str(e))
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Feedback submission failed",
                "message": str(e)
            }
        )


async def _store_context_and_patterns(context_id: str, problem_statement: str, result_data: Dict[str, Any]) -> None:
    """Background task to store context and learning patterns."""
    
    try:
        # Load and save context
        context_manager = MCPContextManager()
        context = context_manager.get_context(context_id)
        
        if context:
            await context_storage.save_context(context)
            
            # Store successful solution pattern if completed successfully
            if context.workspace.execution_state.value == "completed":
                success_metrics = {
                    "workflows_generated": len(context.workspace.generated_workflows),
                    "execution_time": context.introspection.performance_metrics.total_duration,
                    "complexity_handled": context.plan.complexity_score
                }
                
                await vector_store.store_successful_solution(
                    problem_statement,
                    context.model_dump(),
                    success_metrics
                )
                
                # Store template usage patterns
                template_recommendations = context.workspace.intermediate_data.get("template_recommendations", [])
                for recommendation in template_recommendations:
                    await vector_store.store_template_usage(
                        recommendation["name"],
                        context.model_dump(),
                        recommendation.get("customizations", []),
                        True  # Assume success since workflow completed
                    )
        
        logger.info("Background storage completed", context_id=context_id)
        
    except Exception as e:
        logger.error("Background storage failed", context_id=context_id, error=str(e))


async def _process_feedback_for_learning(context, feedback_data: Dict[str, Any]) -> None:
    """Background task to process feedback for machine learning."""
    
    try:
        # Update template usage with feedback
        template_recommendations = context.workspace.intermediate_data.get("template_recommendations", [])
        
        for recommendation in template_recommendations:
            await vector_store.store_template_usage(
                recommendation["name"],
                context.model_dump(),
                recommendation.get("customizations", []),
                feedback_data.get("successful", True)
            )
        
        # Store execution pattern with feedback
        execution_pattern = {
            "context_id": context.context_id,
            "workflow_type": context.workspace.intermediate_data.get("workflow_type"),
            "integrations": [integration.value for integration in context.tools.required_integrations],
            "total_steps": len(context.plan.steps),
            "execution_time": context.introspection.performance_metrics.total_duration,
            "success": feedback_data.get("successful", True),
            "user_rating": feedback_data.get("rating", 0),
            "timestamp": datetime.utcnow().timestamp()
        }
        
        await vector_store.store_execution_pattern(execution_pattern)
        
        logger.info("Feedback processed for learning", context_id=context.context_id)
        
    except Exception as e:
        logger.error("Feedback processing failed", error=str(e))