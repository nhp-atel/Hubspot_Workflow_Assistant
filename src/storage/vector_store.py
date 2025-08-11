"""Vector store implementation for learned patterns and templates."""

import json
import os
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
import chromadb
from chromadb.config import Settings
import numpy as np

from ..utils.config import get_settings
from ..utils.logging import LoggerMixin


class VectorStore(LoggerMixin):
    """Vector store for storing and retrieving learned patterns and templates."""
    
    def __init__(self, persist_directory: Optional[str] = None):
        """Initialize vector store.
        
        Args:
            persist_directory: Directory to persist vector store data
        """
        settings = get_settings()
        self.persist_directory = persist_directory or settings.vector_store_path
        
        # Ensure directory exists
        Path(self.persist_directory).mkdir(parents=True, exist_ok=True)
        
        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Initialize collections
        self._initialize_collections()
        
        self.logger.info("Vector store initialized", persist_directory=self.persist_directory)
    
    def _initialize_collections(self) -> None:
        """Initialize vector store collections."""
        
        # Collection for problem statements and their solutions
        self.problem_solutions = self.client.get_or_create_collection(
            name="problem_solutions",
            metadata={"description": "Problem statements mapped to successful solutions"}
        )
        
        # Collection for workflow templates and their usage patterns
        self.template_patterns = self.client.get_or_create_collection(
            name="template_patterns",
            metadata={"description": "Template usage patterns and customizations"}
        )
        
        # Collection for execution patterns and optimizations
        self.execution_patterns = self.client.get_or_create_collection(
            name="execution_patterns",
            metadata={"description": "Execution patterns and performance optimizations"}
        )
        
        self.logger.info("Vector store collections initialized")
    
    async def store_successful_solution(self, problem_statement: str, context_data: Dict[str, Any], success_metrics: Dict[str, Any]) -> str:
        """Store a successful problem solution for future reference."""
        
        try:
            # Create document ID
            doc_id = f"solution_{int(context_data.get('created_at', 0))}"
            
            # Prepare document
            document = {
                "problem_statement": problem_statement,
                "solution_summary": self._create_solution_summary(context_data),
                "success_metrics": success_metrics,
                "context_id": context_data.get("context_id"),
                "execution_state": context_data.get("workspace", {}).get("execution_state"),
                "workflows_generated": len(context_data.get("workspace", {}).get("generated_workflows", [])),
                "integrations_used": [integration for integration in context_data.get("tools", {}).get("required_integrations", [])],
                "complexity_score": context_data.get("plan", {}).get("complexity_score", 1),
                "timestamp": context_data.get("created_at")
            }
            
            # Store in vector database
            self.problem_solutions.add(
                documents=[problem_statement],
                metadatas=[document],
                ids=[doc_id]
            )
            
            self.logger.info("Successful solution stored", doc_id=doc_id)
            return doc_id
            
        except Exception as e:
            self.logger.error("Failed to store successful solution", error=str(e))
            return ""
    
    async def find_similar_problems(self, problem_statement: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find similar problems and their solutions."""
        
        try:
            # Query similar problems
            results = self.problem_solutions.query(
                query_texts=[problem_statement],
                n_results=limit,
                include=["documents", "metadatas", "distances"]
            )
            
            similar_problems = []
            
            if results["documents"] and results["documents"][0]:
                for i, doc in enumerate(results["documents"][0]):
                    similar_problems.append({
                        "problem_statement": doc,
                        "metadata": results["metadatas"][0][i],
                        "similarity_score": 1 - results["distances"][0][i],  # Convert distance to similarity
                        "confidence": self._calculate_confidence(results["distances"][0][i])
                    })
            
            self.logger.info("Found similar problems", count=len(similar_problems))
            return similar_problems
            
        except Exception as e:
            self.logger.error("Failed to find similar problems", error=str(e))
            return []
    
    async def store_template_usage(self, template_name: str, context_data: Dict[str, Any], customizations: List[str], success: bool) -> str:
        """Store template usage pattern."""
        
        try:
            doc_id = f"template_{template_name}_{int(context_data.get('created_at', 0))}"
            
            document = {
                "template_name": template_name,
                "customizations": customizations,
                "success": success,
                "context_id": context_data.get("context_id"),
                "integrations": [integration for integration in context_data.get("tools", {}).get("required_integrations", [])],
                "workflow_type": context_data.get("workspace", {}).get("intermediate_data", {}).get("workflow_type"),
                "complexity_score": context_data.get("plan", {}).get("complexity_score", 1),
                "execution_time": context_data.get("introspection", {}).get("performance_metrics", {}).get("total_duration"),
                "timestamp": context_data.get("created_at")
            }
            
            # Create search text
            search_text = f"{template_name} {' '.join(customizations)} {document.get('workflow_type', '')} {' '.join(document.get('integrations', []))}"
            
            self.template_patterns.add(
                documents=[search_text],
                metadatas=[document],
                ids=[doc_id]
            )
            
            self.logger.info("Template usage stored", doc_id=doc_id, template=template_name)
            return doc_id
            
        except Exception as e:
            self.logger.error("Failed to store template usage", error=str(e))
            return ""
    
    async def get_template_recommendations(self, integrations: List[str], workflow_type: str, complexity: int) -> List[Dict[str, Any]]:
        """Get template recommendations based on requirements."""
        
        try:
            # Create query text
            query_text = f"{workflow_type} {' '.join(integrations)} complexity_{complexity}"
            
            results = self.template_patterns.query(
                query_texts=[query_text],
                n_results=10,
                include=["documents", "metadatas", "distances"]
            )
            
            recommendations = []
            
            if results["documents"] and results["documents"][0]:
                # Group by template name and calculate success rates
                template_stats = {}
                
                for i, metadata in enumerate(results["metadatas"][0]):
                    template_name = metadata["template_name"]
                    success = metadata["success"]
                    
                    if template_name not in template_stats:
                        template_stats[template_name] = {
                            "total_uses": 0,
                            "successes": 0,
                            "customizations": set(),
                            "avg_execution_time": 0,
                            "similarity_scores": []
                        }
                    
                    stats = template_stats[template_name]
                    stats["total_uses"] += 1
                    if success:
                        stats["successes"] += 1
                    
                    stats["customizations"].update(metadata.get("customizations", []))
                    
                    if metadata.get("execution_time"):
                        stats["avg_execution_time"] = (stats["avg_execution_time"] + metadata["execution_time"]) / 2
                    
                    stats["similarity_scores"].append(1 - results["distances"][0][i])
                
                # Convert to recommendations
                for template_name, stats in template_stats.items():
                    success_rate = stats["successes"] / stats["total_uses"] if stats["total_uses"] > 0 else 0
                    avg_similarity = np.mean(stats["similarity_scores"]) if stats["similarity_scores"] else 0
                    
                    recommendations.append({
                        "template_name": template_name,
                        "success_rate": success_rate,
                        "confidence": avg_similarity * success_rate,  # Combined score
                        "total_uses": stats["total_uses"],
                        "common_customizations": list(stats["customizations"])[:5],  # Top 5
                        "avg_execution_time": stats["avg_execution_time"]
                    })
                
                # Sort by confidence
                recommendations.sort(key=lambda x: x["confidence"], reverse=True)
            
            self.logger.info("Generated template recommendations", count=len(recommendations))
            return recommendations[:5]  # Top 5 recommendations
            
        except Exception as e:
            self.logger.error("Failed to get template recommendations", error=str(e))
            return []
    
    async def store_execution_pattern(self, pattern_data: Dict[str, Any]) -> str:
        """Store execution pattern for optimization."""
        
        try:
            doc_id = f"execution_{pattern_data.get('context_id')}_{int(pattern_data.get('timestamp', 0))}"
            
            # Create search text
            search_text = f"execution {pattern_data.get('workflow_type', '')} {' '.join(pattern_data.get('integrations', []))} steps_{pattern_data.get('total_steps', 0)}"
            
            self.execution_patterns.add(
                documents=[search_text],
                metadatas=[pattern_data],
                ids=[doc_id]
            )
            
            self.logger.info("Execution pattern stored", doc_id=doc_id)
            return doc_id
            
        except Exception as e:
            self.logger.error("Failed to store execution pattern", error=str(e))
            return ""
    
    async def get_optimization_suggestions(self, current_pattern: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get optimization suggestions based on similar execution patterns."""
        
        try:
            # Create query from current pattern
            query_text = f"execution {current_pattern.get('workflow_type', '')} {' '.join(current_pattern.get('integrations', []))} steps_{current_pattern.get('total_steps', 0)}"
            
            results = self.execution_patterns.query(
                query_texts=[query_text],
                n_results=10,
                include=["documents", "metadatas", "distances"]
            )
            
            suggestions = []
            
            if results["metadatas"] and results["metadatas"][0]:
                current_duration = current_pattern.get("execution_time", 0)
                
                for i, metadata in enumerate(results["metadatas"][0]):
                    pattern_duration = metadata.get("execution_time", 0)
                    
                    # Only suggest if significantly better performance
                    if pattern_duration < current_duration * 0.8:  # 20% improvement
                        improvement_percent = ((current_duration - pattern_duration) / current_duration) * 100
                        
                        suggestions.append({
                            "optimization_type": "execution_speed",
                            "improvement_percent": improvement_percent,
                            "similarity_score": 1 - results["distances"][0][i],
                            "pattern_metadata": metadata,
                            "suggestion": f"Consider optimization pattern that reduced execution time by {improvement_percent:.1f}%"
                        })
            
            # Sort by improvement potential
            suggestions.sort(key=lambda x: x["improvement_percent"], reverse=True)
            
            self.logger.info("Generated optimization suggestions", count=len(suggestions))
            return suggestions[:3]  # Top 3 suggestions
            
        except Exception as e:
            self.logger.error("Failed to get optimization suggestions", error=str(e))
            return []
    
    def _create_solution_summary(self, context_data: Dict[str, Any]) -> str:
        """Create a concise summary of the solution."""
        
        objectives = context_data.get("goals", {}).get("structured_objectives", [])
        integrations = context_data.get("tools", {}).get("required_integrations", [])
        workflows_count = len(context_data.get("workspace", {}).get("generated_workflows", []))
        
        summary = f"Generated {workflows_count} workflows using {', '.join(integrations)} integrations to achieve: {', '.join(objectives[:3])}"
        
        if len(objectives) > 3:
            summary += f" (and {len(objectives) - 3} more objectives)"
        
        return summary
    
    def _calculate_confidence(self, distance: float) -> float:
        """Calculate confidence score from distance."""
        # Convert distance to confidence (0-1 scale)
        # Lower distance = higher confidence
        return max(0, 1 - (distance / 2))  # Assuming max meaningful distance is 2
    
    async def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about vector store collections."""
        
        try:
            stats = {}
            
            # Problem solutions stats
            problem_count = self.problem_solutions.count()
            stats["problem_solutions"] = {
                "total_documents": problem_count,
                "collection_name": "problem_solutions"
            }
            
            # Template patterns stats
            template_count = self.template_patterns.count()
            stats["template_patterns"] = {
                "total_documents": template_count,
                "collection_name": "template_patterns"
            }
            
            # Execution patterns stats
            execution_count = self.execution_patterns.count()
            stats["execution_patterns"] = {
                "total_documents": execution_count,
                "collection_name": "execution_patterns"
            }
            
            stats["total_documents"] = problem_count + template_count + execution_count
            
            return stats
            
        except Exception as e:
            self.logger.error("Failed to get collection stats", error=str(e))
            return {}
    
    async def cleanup_old_data(self, days_old: int = 30) -> int:
        """Clean up old vector store data."""
        
        try:
            from datetime import timedelta
            cutoff_timestamp = (datetime.utcnow() - timedelta(days=days_old)).timestamp()
            
            deleted_count = 0
            
            # Note: ChromaDB doesn't have built-in timestamp filtering for deletion
            # This would need to be implemented by querying all documents and filtering
            # For now, we'll just log the intent
            
            self.logger.info("Vector store cleanup requested", 
                           days_old=days_old, 
                           cutoff_timestamp=cutoff_timestamp)
            
            return deleted_count
            
        except Exception as e:
            self.logger.error("Failed to cleanup old data", error=str(e))
            return 0