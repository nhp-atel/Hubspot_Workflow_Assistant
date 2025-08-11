"""Template manager for n8n workflow templates."""

import json
import os
from typing import Dict, Any, List, Optional
from pathlib import Path
from ..utils.logging import LoggerMixin


class TemplateManager(LoggerMixin):
    """Manager for n8n workflow templates."""
    
    def __init__(self, template_dir: Optional[str] = None):
        """Initialize template manager.
        
        Args:
            template_dir: Directory containing template files
        """
        self.template_dir = Path(template_dir) if template_dir else Path(__file__).parent / "templates"
        self.template_dir.mkdir(exist_ok=True)
        
        # Initialize with base templates
        self._initialize_base_templates()
        
        self.logger.info("Template manager initialized", template_dir=str(self.template_dir))
    
    def _initialize_base_templates(self) -> None:
        """Initialize base n8n workflow templates."""
        
        templates = {
            "controller_workflow": self._create_controller_workflow_template(),
            "hubspot_contact_sync": self._create_hubspot_contact_sync_template(),
            "hubspot_deal_pipeline": self._create_hubspot_deal_pipeline_template(),
            "slack_notification_system": self._create_slack_notification_template(),
            "webhook_to_hubspot_leads": self._create_webhook_to_hubspot_template(),
            "multi_system_sync": self._create_multi_system_sync_template()
        }
        
        # Save templates to files if they don't exist
        for template_name, template_data in templates.items():
            template_file = self.template_dir / f"{template_name}.json"
            if not template_file.exists():
                with open(template_file, 'w') as f:
                    json.dump(template_data, f, indent=2)
                
                self.logger.info("Created template file", template=template_name)
    
    def get_template(self, template_name: str) -> Optional[Dict[str, Any]]:
        """Get template by name."""
        template_file = self.template_dir / f"{template_name}.json"
        
        if not template_file.exists():
            self.logger.warning("Template not found", template=template_name)
            return None
        
        try:
            with open(template_file, 'r') as f:
                template_data = json.load(f)
            
            self.logger.info("Template loaded", template=template_name)
            return template_data
            
        except Exception as e:
            self.logger.error("Failed to load template", template=template_name, error=str(e))
            return None
    
    def list_templates(self) -> List[str]:
        """List all available templates."""
        templates = []
        
        for file_path in self.template_dir.glob("*.json"):
            template_name = file_path.stem
            templates.append(template_name)
        
        return sorted(templates)
    
    def save_template(self, template_name: str, template_data: Dict[str, Any]) -> bool:
        """Save template to file."""
        try:
            template_file = self.template_dir / f"{template_name}.json"
            
            with open(template_file, 'w') as f:
                json.dump(template_data, f, indent=2)
            
            self.logger.info("Template saved", template=template_name)
            return True
            
        except Exception as e:
            self.logger.error("Failed to save template", template=template_name, error=str(e))
            return False
    
    def _create_controller_workflow_template(self) -> Dict[str, Any]:
        """Create controller workflow template for orchestration."""
        return {
            "name": "HubSpot Controller Workflow",
            "nodes": [
                {
                    "parameters": {
                        "path": "hubspot-automation",
                        "options": {}
                    },
                    "id": "webhook-1",
                    "name": "Webhook",
                    "type": "n8n-nodes-base.webhook",
                    "typeVersion": 1,
                    "position": [240, 300],
                    "webhookId": "controller-webhook"
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "execution_id",
                                    "value": "={{$json.body.execution_id || $now}}"
                                },
                                {
                                    "name": "problem_statement", 
                                    "value": "={{$json.body.problem_statement}}"
                                },
                                {
                                    "name": "context_id",
                                    "value": "={{$json.body.context_id}}"
                                }
                            ]
                        },
                        "options": {}
                    },
                    "id": "set-1",
                    "name": "Parse Input",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [460, 300]
                },
                {
                    "parameters": {
                        "conditions": {
                            "string": [
                                {
                                    "value1": "={{$json.problem_statement}}",
                                    "operation": "isNotEmpty"
                                }
                            ]
                        }
                    },
                    "id": "if-1",
                    "name": "Validate Input",
                    "type": "n8n-nodes-base.if",
                    "typeVersion": 1,
                    "position": [680, 300]
                },
                {
                    "parameters": {
                        "workflowId": "={{$json.context_id}}_main",
                        "waitForExecution": True
                    },
                    "id": "execute-workflow-1",
                    "name": "Execute Main Workflow",
                    "type": "n8n-nodes-base.executeWorkflow",
                    "typeVersion": 1,
                    "position": [900, 180]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "error",
                                    "value": "Invalid input: problem_statement required"
                                },
                                {
                                    "name": "success",
                                    "value": "false"
                                }
                            ]
                        }
                    },
                    "id": "set-2",
                    "name": "Error Response",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [900, 420]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "success",
                                    "value": "true"
                                },
                                {
                                    "name": "execution_id",
                                    "value": "={{$json.execution_id}}"
                                },
                                {
                                    "name": "result",
                                    "value": "={{$json}}"
                                }
                            ]
                        }
                    },
                    "id": "set-3",
                    "name": "Success Response",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [1120, 180]
                }
            ],
            "connections": {
                "Webhook": {
                    "main": [
                        [
                            {
                                "node": "Parse Input",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Parse Input": {
                    "main": [
                        [
                            {
                                "node": "Validate Input",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Validate Input": {
                    "main": [
                        [
                            {
                                "node": "Execute Main Workflow",
                                "type": "main",
                                "index": 0
                            }
                        ],
                        [
                            {
                                "node": "Error Response",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Execute Main Workflow": {
                    "main": [
                        [
                            {
                                "node": "Success Response",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                }
            },
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    
    def _create_hubspot_contact_sync_template(self) -> Dict[str, Any]:
        """Create HubSpot contact sync template."""
        return {
            "name": "HubSpot Contact Sync",
            "nodes": [
                {
                    "parameters": {
                        "path": "sync-contact",
                        "options": {}
                    },
                    "id": "webhook-1",
                    "name": "Webhook Trigger",
                    "type": "n8n-nodes-base.webhook",
                    "typeVersion": 1,
                    "position": [240, 300]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "email",
                                    "value": "={{$json.body.email}}"
                                },
                                {
                                    "name": "firstname",
                                    "value": "={{$json.body.firstname || $json.body.first_name}}"
                                },
                                {
                                    "name": "lastname",
                                    "value": "={{$json.body.lastname || $json.body.last_name}}"
                                },
                                {
                                    "name": "company",
                                    "value": "={{$json.body.company}}"
                                },
                                {
                                    "name": "phone",
                                    "value": "={{$json.body.phone}}"
                                }
                            ]
                        }
                    },
                    "id": "set-1",
                    "name": "Map Contact Data",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [460, 300]
                },
                {
                    "parameters": {
                        "conditions": {
                            "string": [
                                {
                                    "value1": "={{$json.email}}",
                                    "operation": "isNotEmpty"
                                }
                            ]
                        }
                    },
                    "id": "if-1",
                    "name": "Validate Email",
                    "type": "n8n-nodes-base.if",
                    "typeVersion": 1,
                    "position": [680, 300]
                },
                {
                    "parameters": {
                        "resource": "contact",
                        "operation": "upsert",
                        "email": "={{$json.email}}",
                        "additionalFields": {
                            "firstname": "={{$json.firstname}}",
                            "lastname": "={{$json.lastname}}",
                            "company": "={{$json.company}}",
                            "phone": "={{$json.phone}}"
                        }
                    },
                    "id": "hubspot-1",
                    "name": "Create/Update Contact",
                    "type": "n8n-nodes-base.hubspot",
                    "typeVersion": 1,
                    "position": [900, 180]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "error",
                                    "value": "Email is required"
                                },
                                {
                                    "name": "success",
                                    "value": "false"
                                }
                            ]
                        }
                    },
                    "id": "set-2",
                    "name": "Error - No Email",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [900, 420]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "success",
                                    "value": "true"
                                },
                                {
                                    "name": "contact_id",
                                    "value": "={{$json.id}}"
                                },
                                {
                                    "name": "message",
                                    "value": "Contact synced successfully"
                                }
                            ]
                        }
                    },
                    "id": "set-3",
                    "name": "Success Response",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [1120, 180]
                }
            ],
            "connections": {
                "Webhook Trigger": {
                    "main": [
                        [
                            {
                                "node": "Map Contact Data",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Map Contact Data": {
                    "main": [
                        [
                            {
                                "node": "Validate Email",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Validate Email": {
                    "main": [
                        [
                            {
                                "node": "Create/Update Contact",
                                "type": "main",
                                "index": 0
                            }
                        ],
                        [
                            {
                                "node": "Error - No Email",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Create/Update Contact": {
                    "main": [
                        [
                            {
                                "node": "Success Response",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                }
            },
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    
    def _create_hubspot_deal_pipeline_template(self) -> Dict[str, Any]:
        """Create HubSpot deal management template."""
        return {
            "name": "HubSpot Deal Pipeline",
            "nodes": [
                {
                    "parameters": {
                        "resource": "deal",
                        "event": "deal.propertyChange",
                        "properties": ["dealstage", "amount", "dealname"]
                    },
                    "id": "hubspot-trigger-1",
                    "name": "Deal Updated",
                    "type": "n8n-nodes-base.hubspotTrigger",
                    "typeVersion": 1,
                    "position": [240, 300]
                },
                {
                    "parameters": {
                        "conditions": {
                            "string": [
                                {
                                    "value1": "={{$json.dealstage}}",
                                    "value2": "closedwon"
                                }
                            ]
                        }
                    },
                    "id": "switch-1",
                    "name": "Check Deal Stage",
                    "type": "n8n-nodes-base.switch",
                    "typeVersion": 1,
                    "position": [460, 300]
                },
                {
                    "parameters": {
                        "resource": "contact",
                        "operation": "get",
                        "contactId": "={{$json.associations.contacts[0]}}"
                    },
                    "id": "hubspot-2",
                    "name": "Get Contact Info",
                    "type": "n8n-nodes-base.hubspot",
                    "typeVersion": 1,
                    "position": [680, 180]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "deal_name",
                                    "value": "={{$json.dealname}}"
                                },
                                {
                                    "name": "amount",
                                    "value": "={{$json.amount}}"
                                },
                                {
                                    "name": "contact_name",
                                    "value": "={{$json.firstname}} {{$json.lastname}}"
                                },
                                {
                                    "name": "contact_email",
                                    "value": "={{$json.email}}"
                                }
                            ]
                        }
                    },
                    "id": "set-1",
                    "name": "Prepare Notification",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [900, 180]
                }
            ],
            "connections": {
                "Deal Updated": {
                    "main": [
                        [
                            {
                                "node": "Check Deal Stage",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Check Deal Stage": {
                    "main": [
                        [
                            {
                                "node": "Get Contact Info",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Get Contact Info": {
                    "main": [
                        [
                            {
                                "node": "Prepare Notification",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                }
            },
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    
    def _create_slack_notification_template(self) -> Dict[str, Any]:
        """Create Slack notification template."""
        return {
            "name": "Slack Notification System",
            "nodes": [
                {
                    "parameters": {
                        "path": "slack-notify",
                        "options": {}
                    },
                    "id": "webhook-1",
                    "name": "Webhook",
                    "type": "n8n-nodes-base.webhook",
                    "typeVersion": 1,
                    "position": [240, 300]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "channel",
                                    "value": "={{$json.body.channel || '#general'}}"
                                },
                                {
                                    "name": "message",
                                    "value": "={{$json.body.message}}"
                                },
                                {
                                    "name": "title",
                                    "value": "={{$json.body.title || 'Notification'}}"
                                },
                                {
                                    "name": "priority",
                                    "value": "={{$json.body.priority || 'normal'}}"
                                }
                            ]
                        }
                    },
                    "id": "set-1",
                    "name": "Parse Message Data",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [460, 300]
                },
                {
                    "parameters": {
                        "channel": "={{$json.channel}}",
                        "text": "={{$json.title}}",
                        "attachments": [
                            {
                                "color": "good",
                                "text": "={{$json.message}}",
                                "ts": "={{Math.floor(Date.now() / 1000)}}"
                            }
                        ],
                        "otherOptions": {
                            "mrkdwn": True
                        }
                    },
                    "id": "slack-1",
                    "name": "Send to Slack",
                    "type": "n8n-nodes-base.slack",
                    "typeVersion": 1,
                    "position": [680, 300]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "success",
                                    "value": "true"
                                },
                                {
                                    "name": "message",
                                    "value": "Notification sent successfully"
                                },
                                {
                                    "name": "timestamp",
                                    "value": "={{$json.ts}}"
                                }
                            ]
                        }
                    },
                    "id": "set-2",
                    "name": "Success Response",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [900, 300]
                }
            ],
            "connections": {
                "Webhook": {
                    "main": [
                        [
                            {
                                "node": "Parse Message Data",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Parse Message Data": {
                    "main": [
                        [
                            {
                                "node": "Send to Slack",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Send to Slack": {
                    "main": [
                        [
                            {
                                "node": "Success Response",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                }
            },
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    
    def _create_webhook_to_hubspot_template(self) -> Dict[str, Any]:
        """Create webhook to HubSpot leads template."""
        return {
            "name": "Webhook to HubSpot Leads",
            "nodes": [
                {
                    "parameters": {
                        "path": "lead-capture",
                        "options": {}
                    },
                    "id": "webhook-1", 
                    "name": "Lead Webhook",
                    "type": "n8n-nodes-base.webhook",
                    "typeVersion": 1,
                    "position": [240, 300]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "email",
                                    "value": "={{$json.body.email}}"
                                },
                                {
                                    "name": "firstname", 
                                    "value": "={{$json.body.first_name || $json.body.firstname}}"
                                },
                                {
                                    "name": "lastname",
                                    "value": "={{$json.body.last_name || $json.body.lastname}}"
                                },
                                {
                                    "name": "company",
                                    "value": "={{$json.body.company}}"
                                },
                                {
                                    "name": "lead_source", 
                                    "value": "={{$json.body.source || 'Website Form'}}"
                                }
                            ]
                        }
                    },
                    "id": "set-1",
                    "name": "Map Lead Data",
                    "type": "n8n-nodes-base.set", 
                    "typeVersion": 1,
                    "position": [460, 300]
                },
                {
                    "parameters": {
                        "resource": "contact",
                        "operation": "create",
                        "email": "={{$json.email}}",
                        "additionalFields": {
                            "firstname": "={{$json.firstname}}",
                            "lastname": "={{$json.lastname}}",
                            "company": "={{$json.company}}",
                            "hs_lead_status": "NEW"
                        }
                    },
                    "id": "hubspot-1",
                    "name": "Create HubSpot Contact",
                    "type": "n8n-nodes-base.hubspot",
                    "typeVersion": 1,
                    "position": [680, 300]
                },
                {
                    "parameters": {
                        "workflowId": "slack_notification_system",
                        "waitForExecution": False,
                        "data": {
                            "channel": "#sales",
                            "title": "New Lead Captured",
                            "message": "New lead: {{$json.firstname}} {{$json.lastname}} ({{$json.email}}) from {{$json.company}}"
                        }
                    },
                    "id": "execute-workflow-1",
                    "name": "Notify Sales Team",
                    "type": "n8n-nodes-base.executeWorkflow",
                    "typeVersion": 1,
                    "position": [900, 300]
                }
            ],
            "connections": {
                "Lead Webhook": {
                    "main": [
                        [
                            {
                                "node": "Map Lead Data",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Map Lead Data": {
                    "main": [
                        [
                            {
                                "node": "Create HubSpot Contact",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Create HubSpot Contact": {
                    "main": [
                        [
                            {
                                "node": "Notify Sales Team",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                }
            },
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    
    def _create_multi_system_sync_template(self) -> Dict[str, Any]:
        """Create multi-system synchronization template."""
        return {
            "name": "Multi-System Sync",
            "nodes": [
                {
                    "parameters": {
                        "path": "multi-sync",
                        "options": {}
                    },
                    "id": "webhook-1",
                    "name": "Sync Trigger",
                    "type": "n8n-nodes-base.webhook",
                    "typeVersion": 1,
                    "position": [240, 300]
                },
                {
                    "parameters": {
                        "workflowId": "hubspot_contact_sync",
                        "waitForExecution": True
                    },
                    "id": "execute-workflow-1",
                    "name": "Sync to HubSpot",
                    "type": "n8n-nodes-base.executeWorkflow",
                    "typeVersion": 1,
                    "position": [460, 200]
                },
                {
                    "parameters": {
                        "workflowId": "slack_notification_system",
                        "waitForExecution": False
                    },
                    "id": "execute-workflow-2",
                    "name": "Notify Slack",
                    "type": "n8n-nodes-base.executeWorkflow",
                    "typeVersion": 1,
                    "position": [460, 400]
                },
                {
                    "parameters": {
                        "mode": "combine",
                        "combineBy": "combineByPosition"
                    },
                    "id": "merge-1",
                    "name": "Combine Results",
                    "type": "n8n-nodes-base.merge",
                    "typeVersion": 1,
                    "position": [680, 300]
                },
                {
                    "parameters": {
                        "values": {
                            "string": [
                                {
                                    "name": "success",
                                    "value": "true"
                                },
                                {
                                    "name": "message",
                                    "value": "Multi-system sync completed"
                                },
                                {
                                    "name": "timestamp",
                                    "value": "={{new Date().toISOString()}}"
                                }
                            ]
                        }
                    },
                    "id": "set-1",
                    "name": "Final Response",
                    "type": "n8n-nodes-base.set",
                    "typeVersion": 1,
                    "position": [900, 300]
                }
            ],
            "connections": {
                "Sync Trigger": {
                    "main": [
                        [
                            {
                                "node": "Sync to HubSpot",
                                "type": "main",
                                "index": 0
                            },
                            {
                                "node": "Notify Slack",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Sync to HubSpot": {
                    "main": [
                        [
                            {
                                "node": "Combine Results",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                },
                "Notify Slack": {
                    "main": [
                        [
                            {
                                "node": "Combine Results",
                                "type": "main",
                                "index": 1
                            }
                        ]
                    ]
                },
                "Combine Results": {
                    "main": [
                        [
                            {
                                "node": "Final Response",
                                "type": "main",
                                "index": 0
                            }
                        ]
                    ]
                }
            },
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    