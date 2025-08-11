"""Main FastAPI application."""

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import asyncio
from contextlib import asynccontextmanager

from .webhooks import webhook_router
from .monitor import monitor_router
from ..utils.config import get_settings
from ..utils.logging import configure_logging, get_logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger = get_logger("main")
    logger.info("HubSpot Workflow Assistant starting up...")
    
    # Configure logging
    configure_logging()
    
    yield
    
    # Shutdown
    logger.info("HubSpot Workflow Assistant shutting down...")


# Create FastAPI application
app = FastAPI(
    title="HubSpot Workflow Assistant",
    description="""
    Autonomous system that uses Model Context Protocol (MCP) to dynamically generate 
    and execute HubSpot-related workflows in n8n based on natural language problem statements.
    
    ## Features
    
    * **Multi-Agent Orchestration**: LangGraph-based agent system for intelligent workflow generation
    * **MCP Context Management**: Structured context handling following Model Context Protocol patterns  
    * **Dynamic n8n Integration**: Programmatic workflow generation and deployment
    * **Persistent Memory**: Context and execution history storage
    * **Real-time Monitoring**: Workflow execution tracking and analytics
    
    ## Usage
    
    1. Submit a problem statement via `/webhook/generate` endpoint
    2. The system analyzes requirements and generates appropriate workflows
    3. Monitor progress via `/monitor/context/{context_id}` endpoints
    4. Deploy and execute workflows through n8n integration
    """,
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else ["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(webhook_router, prefix="/webhook", tags=["webhooks"])
app.include_router(monitor_router, prefix="/monitor", tags=["monitoring"])

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger = get_logger("main")
    logger.error("Unhandled exception", 
                path=request.url.path,
                method=request.method,
                error=str(exc))
    
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "message": "An unexpected error occurred"
        }
    )


@app.get("/")
async def root():
    """Root endpoint with system information."""
    return {
        "name": "HubSpot Workflow Assistant", 
        "version": "1.0.0",
        "description": "Autonomous workflow generation system using MCP, LangGraph, and n8n",
        "status": "active",
        "endpoints": {
            "generate_workflow": "/webhook/generate",
            "webhook_trigger": "/webhook/trigger/{workflow_id}",
            "context_status": "/monitor/context/{context_id}",
            "workflow_metrics": "/monitor/workflow/{workflow_id}",
            "system_health": "/health"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    logger = get_logger("main")
    
    # Test database connection
    database_healthy = True
    try:
        from ..storage.context_storage import ContextStorage
        storage = ContextStorage()
        # Simple test query
        session = storage.get_session()
        session.execute("SELECT 1")
        session.close()
    except Exception as e:
        database_healthy = False
        logger.warning("Database health check failed", error=str(e))
    
    # Test vector store
    vector_store_healthy = True
    try:
        from ..storage.vector_store import VectorStore
        vector_store = VectorStore()
        await vector_store.get_collection_stats()
    except Exception as e:
        vector_store_healthy = False
        logger.warning("Vector store health check failed", error=str(e))
    
    overall_health = database_healthy and vector_store_healthy
    
    return {
        "status": "healthy" if overall_health else "degraded",
        "timestamp": asyncio.get_event_loop().time(),
        "components": {
            "database": "healthy" if database_healthy else "unhealthy",
            "vector_store": "healthy" if vector_store_healthy else "unhealthy",
            "api": "healthy"
        }
    }


@app.get("/metrics")
async def metrics():
    """System metrics endpoint."""
    try:
        from ..storage.context_storage import ContextStorage
        from ..storage.vector_store import VectorStore
        from ..storage.workflow_registry import WorkflowRegistry
        
        # Get storage metrics
        storage = ContextStorage()
        storage_analytics = await storage.get_analytics()
        
        # Get vector store metrics  
        vector_store = VectorStore()
        vector_stats = await vector_store.get_collection_stats()
        
        # Get workflow registry metrics
        registry = WorkflowRegistry()
        registry_stats = await registry.get_registry_stats()
        
        return {
            "timestamp": asyncio.get_event_loop().time(),
            "storage": storage_analytics,
            "vector_store": vector_stats,
            "workflow_registry": registry_stats,
            "system": {
                "uptime": asyncio.get_event_loop().time(),
                "version": "1.0.0"
            }
        }
        
    except Exception as e:
        logger = get_logger("main")
        logger.error("Failed to get metrics", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve metrics")


if __name__ == "__main__":
    import uvicorn
    
    # Configure logging
    configure_logging()
    
    settings = get_settings()
    
    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )