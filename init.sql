-- Initialize the HubSpot Workflow Assistant database

-- Create database if not exists
-- (This is handled by the POSTGRES_DB environment variable in Docker)

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Create indexes for performance
-- These will be created automatically by SQLAlchemy, but we can add custom ones here

-- Index for context searches
CREATE INDEX IF NOT EXISTS idx_mcp_contexts_execution_state 
ON mcp_contexts(execution_state);

CREATE INDEX IF NOT EXISTS idx_mcp_contexts_created_at 
ON mcp_contexts(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_mcp_contexts_success 
ON mcp_contexts(success);

-- Full text search index for problem statements
CREATE INDEX IF NOT EXISTS idx_mcp_contexts_problem_statement_fts 
ON mcp_contexts USING gin(to_tsvector('english', problem_statement));

-- Index for workflow definitions
CREATE INDEX IF NOT EXISTS idx_workflow_definitions_context_id 
ON workflow_definitions(context_id);

CREATE INDEX IF NOT EXISTS idx_workflow_definitions_deployed 
ON workflow_definitions(deployed);

CREATE INDEX IF NOT EXISTS idx_workflow_definitions_active 
ON workflow_definitions(active);

-- Create a view for analytics
CREATE OR REPLACE VIEW workflow_analytics AS
SELECT 
    DATE(mc.created_at) as date,
    mc.execution_state,
    COUNT(*) as context_count,
    AVG(mc.objectives_count) as avg_objectives,
    AVG(mc.workflows_generated) as avg_workflows,
    SUM(CASE WHEN mc.success THEN 1 ELSE 0 END)::FLOAT / COUNT(*) as success_rate
FROM mcp_contexts mc
GROUP BY DATE(mc.created_at), mc.execution_state
ORDER BY date DESC;

-- Insert initial data (optional)
-- This could include default templates, configurations, etc.

-- Create a function to clean up old data
CREATE OR REPLACE FUNCTION cleanup_old_contexts(days_old INTEGER DEFAULT 90)
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    -- Delete old unsuccessful contexts
    DELETE FROM mcp_contexts 
    WHERE created_at < NOW() - INTERVAL '1 day' * days_old
    AND success = FALSE;
    
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- Grant permissions to the application user
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO workflow_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO workflow_user;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO workflow_user;

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA public 
GRANT ALL PRIVILEGES ON TABLES TO workflow_user;

ALTER DEFAULT PRIVILEGES IN SCHEMA public 
GRANT ALL PRIVILEGES ON SEQUENCES TO workflow_user;

-- Create notification function for real-time updates (optional)
CREATE OR REPLACE FUNCTION notify_context_change()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.execution_state != NEW.execution_state THEN
        PERFORM pg_notify(
            'context_state_change',
            json_build_object(
                'context_id', NEW.context_id,
                'old_state', OLD.execution_state,
                'new_state', NEW.execution_state,
                'timestamp', extract(epoch from now())
            )::text
        );
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger for context state changes
CREATE TRIGGER context_state_change_trigger
    AFTER UPDATE ON mcp_contexts
    FOR EACH ROW
    EXECUTE FUNCTION notify_context_change();

COMMIT;