"""Tests for the sample workflows."""

import pytest

from app.core.engine import WorkflowEngine
from app.core.registry import tool_registry
from app.models.execution import ExecutionStatus
from app.workflows.code_review.workflow import (
    create_code_review_workflow,
    create_simple_analysis_workflow,
    SAMPLE_CODE,
)
from app.workflows.code_review.tools import (
    extract_functions,
    check_complexity,
    detect_issues,
    suggest_improvements,
    evaluate_quality,
)


class TestCodeReviewTools:
    """Tests for individual code review tools."""
    
    def test_extract_functions(self, sample_code: str):
        """Test function extraction from code."""
        state = {"code": sample_code}
        result = extract_functions(state)
        
        assert "functions" in result
        assert len(result["functions"]) == 3  # hello_world, add, complex_function
        
        # Check function names
        names = [f["name"] for f in result["functions"]]
        assert "hello_world" in names
        assert "add" in names
        assert "complex_function" in names
    
    def test_extract_functions_with_syntax_error(self):
        """Test extraction handles syntax errors gracefully."""
        state = {"code": "def broken(: pass"}
        result = extract_functions(state)
        
        assert "parse_error" in result
        assert result["functions"] == []
    
    def test_check_complexity(self):
        """Test complexity calculation."""
        state = {
            "functions": [
                {"name": "simple", "body": "def simple(): return 1"},
                {"name": "complex", "body": "def complex(): if x: for i in y: if z: pass"},
            ]
        }
        result = check_complexity(state)
        
        assert "complexity_scores" in result
        assert result["complexity_scores"]["simple"] < result["complexity_scores"]["complex"]
    
    def test_detect_issues(self):
        """Test issue detection."""
        state = {
            "code": "x" * 150,  # Long line
            "functions": [
                {
                    "name": "too_complex",
                    "line_count": 10,
                    "param_count": 3,
                    "has_docstring": False,
                    "lineno": 1,
                },
            ],
            "complexity_scores": {"too_complex": 15},
        }
        result = detect_issues(state)
        
        assert "issues" in result
        assert len(result["issues"]) > 0
        
        # Check for high complexity issue
        issue_types = [i["type"] for i in result["issues"]]
        assert "high_complexity" in issue_types
        assert "missing_docstring" in issue_types
        assert "long_line" in issue_types
    
    def test_suggest_improvements(self):
        """Test improvement suggestions."""
        state = {
            "issues": [
                {"type": "high_complexity", "severity": "warning", "function": "test"},
                {"type": "missing_docstring", "severity": "info", "function": "test"},
            ]
        }
        result = suggest_improvements(state)
        
        assert "suggestions" in result
        assert len(result["suggestions"]) == 2
        
        # Check priorities
        priorities = [s["priority"] for s in result["suggestions"]]
        assert "high" in priorities  # warning -> high priority
        assert "medium" in priorities  # info -> medium priority
    
    def test_evaluate_quality_good_code(self):
        """Test quality evaluation with good code."""
        state = {
            "avg_complexity": 3,
            "issues": [],
            "functions": [
                {"has_docstring": True, "line_count": 10},
                {"has_docstring": True, "line_count": 15},
            ],
            "threshold": 0.8,
        }
        result = evaluate_quality(state)
        
        assert "quality_score" in result
        assert result["quality_score"] > 0.8
        assert result["meets_threshold"] is True
    
    def test_evaluate_quality_bad_code(self):
        """Test quality evaluation with problematic code."""
        state = {
            "avg_complexity": 15,
            "issues": [
                {"severity": "warning"},
                {"severity": "warning"},
                {"severity": "info"},
            ],
            "functions": [
                {"has_docstring": False, "line_count": 100},
            ],
            "threshold": 0.8,
        }
        result = evaluate_quality(state)
        
        assert result["quality_score"] < 0.8
        assert result["meets_threshold"] is False


class TestCodeReviewWorkflow:
    """Tests for the complete code review workflow."""
    
    @pytest.fixture
    def engine(self) -> WorkflowEngine:
        """Create workflow engine with registered tools."""
        return WorkflowEngine(registry=tool_registry)
    
    def test_simple_analysis_workflow(self, engine: WorkflowEngine, sample_code: str):
        """Test the simple linear analysis workflow."""
        from datetime import datetime
        
        workflow = create_simple_analysis_workflow()
        
        # Convert to GraphDefinition
        from app.models.graph import GraphDefinition
        graph = GraphDefinition(
            id="test-simple-analysis",
            name=workflow.name,
            nodes=workflow.nodes,
            edges=workflow.edges,
            entry_point=workflow.entry_point,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        
        result = engine.execute(
            graph,
            initial_state={
                "code": sample_code,
                "threshold": 0.5,
            }
        )
        
        assert result.status == ExecutionStatus.COMPLETED
        assert "functions" in result.final_state
        assert "complexity_scores" in result.final_state
        assert "issues" in result.final_state
        assert "suggestions" in result.final_state
        assert "quality_score" in result.final_state
    
    def test_full_code_review_workflow(self, engine: WorkflowEngine):
        """Test the full code review workflow with loop."""
        from datetime import datetime
        
        workflow = create_code_review_workflow()
        
        from app.models.graph import GraphDefinition
        graph = GraphDefinition(
            id="test-code-review",
            name=workflow.name,
            nodes=workflow.nodes,
            edges=workflow.edges,
            entry_point=workflow.entry_point,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        
        # Use sample code with low quality threshold
        result = engine.execute(
            graph,
            initial_state={
                "code": SAMPLE_CODE,
                "threshold": 0.5,  # Low threshold to pass
                "max_iterations": 5,
            },
            max_iterations=50,
        )
        
        assert result.status == ExecutionStatus.COMPLETED
        assert "quality_score" in result.final_state
    
    def test_workflow_with_high_threshold(self, engine: WorkflowEngine):
        """Test workflow behavior with unachievable threshold."""
        from datetime import datetime
        
        workflow = create_code_review_workflow()
        
        from app.models.graph import GraphDefinition
        graph = GraphDefinition(
            id="test-high-threshold",
            name=workflow.name,
            nodes=workflow.nodes,
            edges=workflow.edges,
            entry_point=workflow.entry_point,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        
        # Use high threshold that can't be met
        result = engine.execute(
            graph,
            initial_state={
                "code": SAMPLE_CODE,
                "threshold": 0.99,
                "max_iterations": 3,  # Low max to limit loops
            },
            max_iterations=20,
        )
        
        # Should complete (may hit max iterations or end naturally)
        assert result.status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED)
        assert len(result.execution_log) > 0


class TestConditionFunctions:
    """Tests for routing condition functions."""
    
    def test_should_continue_meets_threshold(self):
        """Test should_continue returns END when threshold met."""
        from app.workflows.code_review.tools import should_continue
        
        state = {
            "quality_score": 0.9,
            "threshold": 0.8,
            "_iteration_count": 1,
            "max_iterations": 10,
        }
        
        result = should_continue(state)
        assert result == "END"
    
    def test_should_continue_max_iterations(self):
        """Test should_continue returns END when max iterations reached."""
        from app.workflows.code_review.tools import should_continue
        
        state = {
            "quality_score": 0.5,
            "threshold": 0.8,
            "_iteration_count": 10,
            "max_iterations": 10,
        }
        
        result = should_continue(state)
        assert result == "END"
    
    def test_should_continue_needs_refinement(self):
        """Test should_continue returns refine_code when needed."""
        from app.workflows.code_review.tools import should_continue
        
        state = {
            "quality_score": 0.5,
            "threshold": 0.8,
            "_iteration_count": 1,
            "max_iterations": 10,
        }
        
        result = should_continue(state)
        assert result == "refine_code"

