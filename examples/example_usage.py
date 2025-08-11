#!/usr/bin/env python3
"""
Example usage of the HubSpot Workflow Assistant API.

This script demonstrates how to interact with the system programmatically
to generate, deploy, and monitor HubSpot workflows.
"""

import asyncio
import httpx
import json
import time
from typing import Dict, Any, Optional


class HubSpotWorkflowClient:
    """Client for interacting with the HubSpot Workflow Assistant API."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """Initialize the client.
        
        Args:
            base_url: Base URL of the API server
        """
        self.base_url = base_url.rstrip('/')
        self.client = httpx.AsyncClient(timeout=60.0)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def generate_workflow(
        self, 
        problem_statement: str, 
        user_id: Optional[str] = None,
        preferences: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Generate workflows from a problem statement."""
        
        payload = {
            "problem_statement": problem_statement,
            "user_id": user_id,
            "preferences": preferences
        }
        
        response = await self.client.post(
            f"{self.base_url}/webhook/generate",
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    async def deploy_workflows(self, context_id: str, activate: bool = False) -> Dict[str, Any]:
        """Deploy generated workflows to n8n."""
        
        response = await self.client.post(
            f"{self.base_url}/webhook/deploy/{context_id}",
            params={"activate": activate}
        )
        response.raise_for_status()
        return response.json()
    
    async def get_context_status(self, context_id: str) -> Dict[str, Any]:
        """Get the status of a context."""
        
        response = await self.client.get(f"{self.base_url}/monitor/context/{context_id}")
        response.raise_for_status()
        return response.json()
    
    async def submit_feedback(self, context_id: str, rating: int, comments: str, successful: bool = True) -> Dict[str, Any]:
        """Submit feedback on workflow results."""
        
        payload = {
            "rating": rating,
            "comments": comments,
            "successful": successful
        }
        
        response = await self.client.post(
            f"{self.base_url}/webhook/feedback/{context_id}",
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    async def get_system_analytics(self) -> Dict[str, Any]:
        """Get system analytics."""
        
        response = await self.client.get(f"{self.base_url}/monitor/analytics")
        response.raise_for_status()
        return response.json()
    
    async def wait_for_completion(self, context_id: str, timeout: int = 300) -> Dict[str, Any]:
        """Wait for workflow generation to complete."""
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            status = await self.get_context_status(context_id)
            
            execution_state = status.get("execution_state")
            
            if execution_state in ["completed", "failed"]:
                return status
            
            print(f"Status: {execution_state}, Progress: {status.get('progress', {}).get('percentage', 0):.1f}%")
            await asyncio.sleep(5)
        
        raise TimeoutError(f"Workflow generation did not complete within {timeout} seconds")


async def example_lead_capture_workflow():
    """Example 1: Lead capture and CRM sync workflow."""
    
    print("=== Example 1: Lead Capture & CRM Sync ===")
    
    async with HubSpotWorkflowClient() as client:
        # Generate workflow
        print("🚀 Generating workflow...")
        problem_statement = "Sync leads from website form to HubSpot and alert sales team on Slack when a new qualified lead comes in"
        
        result = await client.generate_workflow(problem_statement)
        context_id = result["context_id"]
        
        print(f"✅ Workflow generation started: {context_id}")
        print(f"   Generated {result['workflows_generated']} workflows")
        
        # Wait for completion
        print("⏳ Waiting for completion...")
        final_status = await client.wait_for_completion(context_id)
        
        print(f"✅ Generation completed: {final_status['execution_state']}")
        print(f"   Workflows: {final_status['workflows']['generated']} generated")
        
        # Deploy workflows
        print("🚢 Deploying workflows...")
        deployment_result = await client.deploy_workflows(context_id, activate=True)
        
        print(f"✅ Deployed {deployment_result['deployed_workflows']} workflows")
        
        # Submit feedback
        await client.submit_feedback(
            context_id,
            rating=5,
            comments="Perfect workflow for our lead capture needs!",
            successful=True
        )
        
        print("✅ Feedback submitted")
        
        return context_id


async def example_deal_pipeline_automation():
    """Example 2: Deal pipeline automation workflow."""
    
    print("\\n=== Example 2: Deal Pipeline Automation ===")
    
    async with HubSpotWorkflowClient() as client:
        problem_statement = """
        When a HubSpot deal reaches 'Closed Won' stage:
        1. Create a new project in Notion with deal details
        2. Send welcome email to the customer
        3. Create follow-up tasks for the customer success team
        4. Schedule a kickoff meeting in calendar
        5. Notify the delivery team on Slack with project details
        """
        
        print("🚀 Generating complex workflow...")
        result = await client.generate_workflow(
            problem_statement,
            preferences={
                "default_integrations": ["hubspot", "notion", "slack", "email", "calendar"],
                "auto_deploy": False
            }
        )
        
        context_id = result["context_id"]
        print(f"✅ Complex workflow started: {context_id}")
        
        # Monitor progress
        final_status = await client.wait_for_completion(context_id)
        
        print(f"✅ Complex workflow completed")
        print(f"   Execution state: {final_status['execution_state']}")
        print(f"   Workflows generated: {final_status['workflows']['generated']}")
        print(f"   Integrations: {', '.join(final_status['integrations']['required'])}")
        print(f"   Complexity score: {final_status['performance']['complexity_score']}")
        
        return context_id


async def example_customer_onboarding():
    """Example 3: Customer onboarding automation."""
    
    print("\\n=== Example 3: Customer Onboarding Automation ===")
    
    async with HubSpotWorkflowClient() as client:
        problem_statement = """
        Automate our customer onboarding process:
        - When a deal closes in HubSpot, trigger the onboarding sequence
        - Send personalized welcome email with next steps
        - Create onboarding tasks in HubSpot with due dates
        - Add customer to appropriate email sequences
        - Create a Notion page with customer information and onboarding checklist
        - Notify customer success team with customer details and priority level
        - Schedule 30-day check-in meeting
        """
        
        print("🚀 Generating onboarding automation...")
        result = await client.generate_workflow(problem_statement)
        context_id = result["context_id"]
        
        print(f"✅ Onboarding workflow generation started: {context_id}")
        
        # Wait and deploy immediately
        final_status = await client.wait_for_completion(context_id)
        
        if final_status["execution_state"] == "completed":
            print("🚢 Auto-deploying onboarding workflows...")
            deployment = await client.deploy_workflows(context_id, activate=True)
            print(f"✅ Deployed and activated {deployment['deployed_workflows']} workflows")
            
            # Print deployment URLs
            for url in deployment.get("workflow_urls", []):
                print(f"   📝 Workflow: {url}")
        
        return context_id


async def demonstrate_monitoring_and_analytics():
    """Demonstrate monitoring and analytics capabilities."""
    
    print("\\n=== System Monitoring & Analytics ===")
    
    async with HubSpotWorkflowClient() as client:
        # Get system analytics
        print("📊 Getting system analytics...")
        analytics = await client.get_system_analytics()
        
        print("📈 System Overview:")
        overview = analytics.get("overview", {})
        print(f"   Total contexts: {overview.get('total_contexts', 0)}")
        print(f"   Successful contexts: {overview.get('successful_contexts', 0)}")
        print(f"   Success rate: {overview.get('success_rate', 0):.1f}%")
        print(f"   Total workflows: {overview.get('total_workflows', 0)}")
        print(f"   Active workflows: {overview.get('active_workflows', 0)}")
        
        print("🧠 Learning System:")
        learning = analytics.get("learning", {})
        print(f"   Stored solutions: {learning.get('stored_solutions', 0)}")
        print(f"   Template patterns: {learning.get('template_patterns', 0)}")
        print(f"   Execution patterns: {learning.get('execution_patterns', 0)}")


async def example_error_handling():
    """Example of error handling."""
    
    print("\\n=== Example: Error Handling ===")
    
    async with HubSpotWorkflowClient() as client:
        try:
            # Attempt to get non-existent context
            await client.get_context_status("non_existent_context")
        except httpx.HTTPStatusError as e:
            print(f"✅ Properly handled 404 error: {e.response.status_code}")
        
        try:
            # Invalid problem statement
            result = await client.generate_workflow("")
        except httpx.HTTPStatusError as e:
            print(f"✅ Properly handled invalid request: {e.response.status_code}")


async def main():
    """Run all examples."""
    
    print("🎯 HubSpot Workflow Assistant - Example Usage")
    print("=" * 50)
    
    try:
        # Test basic connectivity
        async with HubSpotWorkflowClient() as client:
            response = await client.client.get(f"{client.base_url}/health")
            if response.status_code != 200:
                print("❌ API server is not healthy")
                return
            
            health_data = response.json()
            print(f"✅ API server is healthy: {health_data['status']}")
        
        # Run examples
        context_ids = []
        
        # Example 1: Simple lead capture
        context_id = await example_lead_capture_workflow()
        context_ids.append(context_id)
        
        # Example 2: Complex deal pipeline
        context_id = await example_deal_pipeline_automation()
        context_ids.append(context_id)
        
        # Example 3: Customer onboarding
        context_id = await example_customer_onboarding()
        context_ids.append(context_id)
        
        # Monitoring and analytics
        await demonstrate_monitoring_and_analytics()
        
        # Error handling
        await example_error_handling()
        
        print("\\n🎉 All examples completed successfully!")
        print("\\nGenerated context IDs:")
        for i, ctx_id in enumerate(context_ids, 1):
            print(f"   {i}. {ctx_id}")
        
        print("\\n📝 Next steps:")
        print("   1. Check the n8n interface for deployed workflows")
        print("   2. Test workflows by sending data to webhook endpoints")  
        print("   3. Monitor execution via the /monitor endpoints")
        print("   4. Submit feedback to improve the system")
        
    except Exception as e:
        print(f"❌ Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())