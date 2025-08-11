# HubSpot Workflow Assistant - API Examples with cURL

This document provides practical examples of using the HubSpot Workflow Assistant API with cURL commands.

## Prerequisites

- API server running on `http://localhost:8000`
- Valid API credentials configured
- n8n instance accessible
- HubSpot API key configured

## 1. System Health Check

Check if the system is healthy and ready to accept requests:

```bash
curl -X GET "http://localhost:8000/health" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "status": "healthy",
  "timestamp": 1704147200.123,
  "components": {
    "database": "healthy",
    "vector_store": "healthy", 
    "api": "healthy"
  }
}
```

## 2. Generate Simple Lead Capture Workflow

Create a basic workflow for lead capture and CRM sync:

```bash
curl -X POST "http://localhost:8000/webhook/generate" \\
  -H "Content-Type: application/json" \\
  -d '{
    "problem_statement": "Sync leads from website form to HubSpot and alert sales team on Slack",
    "user_id": "demo_user",
    "preferences": {
      "default_integrations": ["hubspot", "slack"],
      "auto_deploy": false
    }
  }'
```

Expected response:
```json
{
  "context_id": "ctx_1704147200",
  "success": true,
  "message": "Successfully generated 2 workflows",
  "workflows_generated": 2,
  "execution_state": "completed", 
  "estimated_completion": "2-5 minutes",
  "workflow_urls": []
}
```

## 3. Monitor Workflow Generation Progress

Check the status of the workflow generation process:

```bash
curl -X GET "http://localhost:8000/monitor/context/ctx_1704147200" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "context_id": "ctx_1704147200",
  "execution_state": "completed",
  "progress": {
    "percentage": 100,
    "completed_steps": 4,
    "total_steps": 4,
    "current_step": null
  },
  "problem_statement": "Sync leads from website form to HubSpot and alert sales team on Slack",
  "objectives": {
    "count": 3,
    "list": [
      "Data synchronization between systems",
      "HubSpot CRM integration", 
      "Slack integration for notifications"
    ],
    "success_criteria": [
      "Data flows correctly between source and destination",
      "Records are created/updated in HubSpot",
      "Slack messages are delivered successfully"
    ]
  },
  "workflows": {
    "generated": 2,
    "deployed": 0,
    "active": 0,
    "definitions": [
      {
        "workflow_id": "ctx_1704147200_webhook_to_hubspot_leads",
        "name": "Webhook to HubSpot Leads - ctx_1704",
        "template_used": "webhook_to_hubspot_leads",
        "deployed": false,
        "deployment_url": null
      }
    ]
  },
  "performance": {
    "total_duration": 45.2,
    "planning_time": 13.56,
    "generation_time": 31.64,
    "complexity_score": 3
  }
}
```

## 4. Deploy Generated Workflows

Deploy the generated workflows to n8n and optionally activate them:

```bash
curl -X POST "http://localhost:8000/webhook/deploy/ctx_1704147200?activate=true" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "success": true,
  "message": "Successfully deployed 2 workflows",
  "context_id": "ctx_1704147200",
  "deployed_workflows": 2,
  "activated": true,
  "workflow_urls": [
    "http://localhost:5678/workflow/123",
    "http://localhost:5678/workflow/124"
  ],
  "n8n_workflow_ids": ["123", "124"]
}
```

## 5. Complex Multi-System Workflow

Generate a complex workflow involving multiple systems:

```bash
curl -X POST "http://localhost:8000/webhook/generate" \\
  -H "Content-Type: application/json" \\
  -d '{
    "problem_statement": "When a HubSpot deal reaches Closed Won stage, create a project in Notion with deal details, send welcome email to customer, create follow-up tasks for customer success team, and notify delivery team on Slack",
    "preferences": {
      "default_integrations": ["hubspot", "notion", "slack", "email"],
      "auto_deploy": false
    }
  }'
```

Expected response:
```json
{
  "context_id": "ctx_1704147300", 
  "success": true,
  "message": "Successfully generated 3 workflows",
  "workflows_generated": 3,
  "execution_state": "completed",
  "estimated_completion": "3-7 minutes"
}
```

## 6. Trigger Deployed Workflow

Trigger a deployed workflow with test data:

```bash
curl -X POST "http://localhost:8000/webhook/trigger/ctx_1704147200_webhook_to_hubspot_leads" \\
  -H "Content-Type: application/json" \\
  -d '{
    "email": "john.doe@example.com",
    "first_name": "John",
    "last_name": "Doe", 
    "company": "Acme Corp",
    "phone": "+1-555-0123",
    "source": "Website Contact Form",
    "message": "Interested in your enterprise solution"
  }'
```

Expected response:
```json
{
  "success": true,
  "message": "Workflow triggered successfully",
  "workflow_id": "ctx_1704147200_webhook_to_hubspot_leads",
  "n8n_workflow_id": "123",
  "execution_id": "exec_456",
  "status": "completed",
  "execution_url": "http://localhost:5678/execution/exec_456"
}
```

## 7. Submit User Feedback

Provide feedback on the generated workflow:

```bash
curl -X POST "http://localhost:8000/webhook/feedback/ctx_1704147200" \\
  -H "Content-Type: application/json" \\
  -d '{
    "rating": 5,
    "comments": "Perfect workflow! Exactly what we needed for our lead capture process.",
    "successful": true
  }'
```

Expected response:
```json
{
  "success": true,
  "message": "Feedback submitted successfully", 
  "context_id": "ctx_1704147200",
  "thank_you": "Your feedback helps improve the system!"
}
```

## 8. List All Contexts

Get a list of all workflow generation contexts:

```bash
curl -X GET "http://localhost:8000/monitor/contexts?limit=10&execution_state=completed" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "contexts": [
    {
      "context_id": "ctx_1704147200",
      "problem_statement": "Sync leads from website form to HubSpot...",
      "execution_state": "completed",
      "objectives_count": 3,
      "workflows_generated": 2, 
      "success": true,
      "created_at": "2024-01-01T12:00:00Z",
      "updated_at": "2024-01-01T12:01:30Z"
    }
  ],
  "count": 1,
  "limit": 10,
  "offset": 0
}
```

## 9. Get Workflow Metrics

Monitor the performance of a deployed workflow:

```bash
curl -X GET "http://localhost:8000/monitor/workflow/ctx_1704147200_webhook_to_hubspot_leads" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "workflow_id": "ctx_1704147200_webhook_to_hubspot_leads",
  "name": "Webhook to HubSpot Leads - ctx_1704",
  "total_executions": 15,
  "successful_executions": 14,
  "failed_executions": 1,
  "success_rate": 0.933,
  "recent_success_rate": 1.0,
  "duration_metrics": {
    "min_duration": 2.1,
    "max_duration": 8.7,
    "avg_duration": 4.2
  },
  "last_execution": "2024-01-01T14:30:00Z",
  "last_execution_success": true,
  "common_errors": {
    "HubSpot API rate limit exceeded": 1
  },
  "status": "active",
  "insights": {
    "recent_success_rate": 1.0,
    "trend": "improving",
    "last_execution_ago": "2 hours ago",
    "most_common_error": null
  }
}
```

## 10. System Analytics

Get comprehensive system analytics:

```bash
curl -X GET "http://localhost:8000/monitor/analytics" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "timestamp": 1704150800.0,
  "overview": {
    "total_contexts": 25,
    "successful_contexts": 23,
    "success_rate": 92.0,
    "total_workflows": 67,
    "active_workflows": 45,
    "total_executions": 1205
  },
  "performance": {
    "average_workflows_per_context": 2.68,
    "overall_success_rate": 0.943,
    "deployment_rate": 67.2
  },
  "learning": {
    "stored_solutions": 23,
    "template_patterns": 45,
    "execution_patterns": 78
  },
  "recent_activity": {
    "contexts_last_week": 8
  }
}
```

## 11. Get Recommendations

Get AI-powered recommendations for improving workflows:

```bash
curl -X GET "http://localhost:8000/monitor/recommendations/ctx_1704147200" \\
  -H "Content-Type: application/json"
```

Expected response:
```json
{
  "context_id": "ctx_1704147200",
  "similar_solutions": [
    {
      "problem_statement": "Capture leads from landing page and sync to CRM",
      "metadata": {
        "workflows_generated": 2,
        "success_metrics": {
          "execution_time": 38.5,
          "complexity_handled": 3
        }
      },
      "similarity_score": 0.89,
      "confidence": 0.85
    }
  ],
  "template_recommendations": [
    {
      "template_name": "webhook_to_hubspot_leads",
      "success_rate": 0.95,
      "confidence": 0.92,
      "total_uses": 15,
      "common_customizations": [
        "webhook_path:lead-capture",
        "slack_channel:#sales"
      ]
    }
  ],
  "optimization_suggestions": [],
  "general_recommendations": [
    "Workflow looks good - consider monitoring execution metrics for further optimization"
  ]
}
```

## 12. Advanced Filtering Examples

### Filter contexts by success status:
```bash
curl -X GET "http://localhost:8000/monitor/contexts?success=true&limit=20" \\
  -H "Content-Type: application/json"
```

### Filter contexts by date range:
```bash
curl -X GET "http://localhost:8000/monitor/contexts?created_after=2024-01-01T00:00:00Z" \\
  -H "Content-Type: application/json"
```

### Get workflows for specific context:
```bash
curl -X GET "http://localhost:8000/monitor/workflows?context_id=ctx_1704147200" \\
  -H "Content-Type: application/json"
```

## Error Handling Examples

### Handle 404 - Context not found:
```bash
curl -X GET "http://localhost:8000/monitor/context/invalid_context_id" \\
  -H "Content-Type: application/json"
```

Response:
```json
{
  "detail": "Context invalid_context_id not found"
}
```

### Handle 400 - Invalid request:
```bash
curl -X POST "http://localhost:8000/webhook/generate" \\
  -H "Content-Type: application/json" \\
  -d '{
    "problem_statement": ""
  }'
```

Response:
```json
{
  "detail": {
    "error": "Workflow generation failed",
    "message": "Problem statement cannot be empty"
  }
}
```

## Webhook Integration Example

After deploying workflows, you can integrate with external systems by sending data to the generated webhook endpoints:

```bash
# Example webhook call from a contact form
curl -X POST "http://localhost:5678/webhook/lead-capture" \\
  -H "Content-Type: application/json" \\
  -d '{
    "body": {
      "email": "prospect@company.com",
      "first_name": "Jane",
      "last_name": "Smith",
      "company": "Tech Solutions Inc",
      "phone": "+1-555-0199",
      "source": "Contact Form",
      "utm_source": "google",
      "utm_campaign": "enterprise_demo"
    }
  }'
```

This will trigger the deployed n8n workflow, which will:
1. Validate the lead data
2. Create/update contact in HubSpot
3. Send notification to sales team on Slack
4. Return success response

## Pro Tips

1. **Use jq for JSON processing:**
   ```bash
   curl -s "http://localhost:8000/monitor/analytics" | jq '.overview'
   ```

2. **Save context IDs for later use:**
   ```bash
   CONTEXT_ID=$(curl -s -X POST "http://localhost:8000/webhook/generate" \\
     -H "Content-Type: application/json" \\
     -d '{"problem_statement": "Your problem here"}' | jq -r '.context_id')
   echo "Generated context: $CONTEXT_ID"
   ```

3. **Monitor deployment status:**
   ```bash
   watch -n 5 "curl -s http://localhost:8000/monitor/context/$CONTEXT_ID | jq '.execution_state'"
   ```

4. **Batch operations:**
   ```bash
   # Deploy multiple contexts
   for ctx in ctx_1 ctx_2 ctx_3; do
     curl -X POST "http://localhost:8000/webhook/deploy/$ctx?activate=true"
   done
   ```