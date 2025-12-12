"""Code review workflow tools.

This module implements the tools for the code review mini-agent workflow:
1. Extract Functions - Parse code and identify all functions
2. Check Complexity - Calculate cyclomatic complexity for each function
3. Detect Issues - Identify common code smells
4. Suggest Improvements - Generate actionable recommendations
5. Evaluate Quality - Score the code quality
6. Refine Code - Apply suggested improvements (for loop)

All tools follow the functional pattern: receive state dict, return modified state dict.
"""

import ast
import re
from typing import Any

from app.core.registry import register_condition, register_tool


@register_tool(
    name="extract_functions",
    description="Parse Python code and extract all function definitions with their details"
)
def extract_functions(state: dict[str, Any]) -> dict[str, Any]:
    """
    Extract function definitions from Python code.
    
    Parses the code using Python's AST module to identify all functions,
    their parameters, docstrings, and line counts.
    """
    code = state.get("code", "")
    functions: list[dict[str, Any]] = []
    
    try:
        tree = ast.parse(code)
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                func_info = {
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": getattr(node, "end_lineno", node.lineno),
                    "parameters": [arg.arg for arg in node.args.args],
                    "param_count": len(node.args.args),
                    "docstring": ast.get_docstring(node) or "",
                    "has_docstring": ast.get_docstring(node) is not None,
                    "decorators": [
                        ast.unparse(d) if hasattr(ast, "unparse") else str(d)
                        for d in node.decorator_list
                    ],
                    "body": ast.unparse(node) if hasattr(ast, "unparse") else "",
                }
                
                # Calculate line count
                if hasattr(node, "end_lineno"):
                    func_info["line_count"] = node.end_lineno - node.lineno + 1
                else:
                    func_info["line_count"] = len(func_info["body"].split("\n"))
                
                functions.append(func_info)
    
    except SyntaxError as e:
        state["parse_error"] = str(e)
        state["functions"] = []
        return state
    
    state["functions"] = functions
    state["function_count"] = len(functions)
    return state


@register_tool(
    name="check_complexity",
    description="Calculate cyclomatic complexity for each function"
)
def check_complexity(state: dict[str, Any]) -> dict[str, Any]:
    """
    Calculate cyclomatic complexity for each function.
    
    Cyclomatic complexity is calculated by counting decision points:
    - if, elif, else
    - for, while loops
    - try, except, finally
    - and, or operators
    - comprehensions
    """
    functions = state.get("functions", [])
    complexity_scores: dict[str, int] = {}
    
    for func in functions:
        body = func.get("body", "")
        
        # Count decision points
        complexity = 1  # Base complexity
        
        # Control flow keywords
        complexity += len(re.findall(r"\bif\b", body))
        complexity += len(re.findall(r"\belif\b", body))
        complexity += len(re.findall(r"\bfor\b", body))
        complexity += len(re.findall(r"\bwhile\b", body))
        complexity += len(re.findall(r"\btry\b", body))
        complexity += len(re.findall(r"\bexcept\b", body))
        
        # Logical operators
        complexity += len(re.findall(r"\band\b", body))
        complexity += len(re.findall(r"\bor\b", body))
        
        # Comprehensions add complexity
        complexity += body.count("[") - body.count("[]")
        
        complexity_scores[func["name"]] = max(1, complexity)
    
    state["complexity_scores"] = complexity_scores
    state["avg_complexity"] = (
        sum(complexity_scores.values()) / len(complexity_scores)
        if complexity_scores else 0
    )
    
    return state


@register_tool(
    name="detect_issues",
    description="Identify common code smells and issues"
)
def detect_issues(state: dict[str, Any]) -> dict[str, Any]:
    """
    Detect common code smells and issues.
    
    Checks for:
    - High cyclomatic complexity (> 10)
    - Long functions (> 50 lines)
    - Too many parameters (> 5)
    - Missing docstrings
    - Long lines (> 100 characters)
    """
    functions = state.get("functions", [])
    complexity_scores = state.get("complexity_scores", {})
    code = state.get("code", "")
    
    issues: list[dict[str, Any]] = []
    
    for func in functions:
        name = func["name"]
        
        # High complexity
        if complexity_scores.get(name, 0) > 10:
            issues.append({
                "type": "high_complexity",
                "severity": "warning",
                "function": name,
                "message": f"Function '{name}' has high cyclomatic complexity: {complexity_scores[name]}",
                "line": func.get("lineno"),
            })
        
        # Long function
        if func.get("line_count", 0) > 50:
            issues.append({
                "type": "long_function",
                "severity": "warning",
                "function": name,
                "message": f"Function '{name}' is too long: {func['line_count']} lines",
                "line": func.get("lineno"),
            })
        
        # Too many parameters
        if func.get("param_count", 0) > 5:
            issues.append({
                "type": "too_many_params",
                "severity": "info",
                "function": name,
                "message": f"Function '{name}' has too many parameters: {func['param_count']}",
                "line": func.get("lineno"),
            })
        
        # Missing docstring
        if not func.get("has_docstring"):
            issues.append({
                "type": "missing_docstring",
                "severity": "info",
                "function": name,
                "message": f"Function '{name}' is missing a docstring",
                "line": func.get("lineno"),
            })
    
    # Check for long lines
    for i, line in enumerate(code.split("\n"), 1):
        if len(line) > 100:
            issues.append({
                "type": "long_line",
                "severity": "info",
                "function": None,
                "message": f"Line {i} exceeds 100 characters ({len(line)} chars)",
                "line": i,
            })
    
    state["issues"] = issues
    state["issue_count"] = len(issues)
    state["warning_count"] = len([i for i in issues if i["severity"] == "warning"])
    
    return state


@register_tool(
    name="suggest_improvements",
    description="Generate actionable recommendations for issues"
)
def suggest_improvements(state: dict[str, Any]) -> dict[str, Any]:
    """
    Generate improvement suggestions based on detected issues.
    
    Provides specific, actionable recommendations for each issue type.
    """
    issues = state.get("issues", [])
    suggestions: list[dict[str, Any]] = []
    
    suggestion_templates = {
        "high_complexity": (
            "Reduce complexity by extracting logic into smaller helper functions. "
            "Consider using early returns to flatten nested conditions."
        ),
        "long_function": (
            "Break down into smaller functions with single responsibilities. "
            "Extract reusable logic into separate functions."
        ),
        "too_many_params": (
            "Group related parameters into a dataclass or dictionary. "
            "Consider using a configuration object pattern."
        ),
        "missing_docstring": (
            "Add a docstring describing the function's purpose, parameters, and return value. "
            "Use Google-style or NumPy-style docstrings for consistency."
        ),
        "long_line": (
            "Break long lines using line continuation or by extracting variables. "
            "Consider reformatting using a tool like Black."
        ),
    }
    
    for issue in issues:
        suggestion = {
            "issue_type": issue["type"],
            "function": issue.get("function"),
            "line": issue.get("line"),
            "recommendation": suggestion_templates.get(
                issue["type"],
                "Review and refactor this code section."
            ),
            "priority": "high" if issue["severity"] == "warning" else "medium",
        }
        suggestions.append(suggestion)
    
    state["suggestions"] = suggestions
    state["suggestion_count"] = len(suggestions)
    
    return state


@register_tool(
    name="evaluate_quality",
    description="Calculate overall code quality score"
)
def evaluate_quality(state: dict[str, Any]) -> dict[str, Any]:
    """
    Evaluate overall code quality based on metrics.
    
    Scoring factors:
    - Complexity penalty: -0.05 per point above 5 average
    - Issue penalty: -0.05 per warning, -0.02 per info
    - Docstring bonus: +0.1 if all functions have docstrings
    - Line count bonus: -0.02 per function over 30 lines
    """
    # Base score
    score = 1.0
    
    # Complexity penalty
    avg_complexity = state.get("avg_complexity", 0)
    if avg_complexity > 5:
        score -= (avg_complexity - 5) * 0.05
    
    # Issue penalties
    issues = state.get("issues", [])
    for issue in issues:
        if issue["severity"] == "warning":
            score -= 0.05
        else:
            score -= 0.02
    
    # Docstring bonus
    functions = state.get("functions", [])
    if functions:
        docstring_ratio = sum(1 for f in functions if f.get("has_docstring")) / len(functions)
        if docstring_ratio == 1.0:
            score += 0.1
        else:
            score -= (1 - docstring_ratio) * 0.1
    
    # Long function penalty
    for func in functions:
        if func.get("line_count", 0) > 30:
            score -= 0.02
    
    # Clamp score between 0 and 1
    score = max(0.0, min(1.0, score))
    
    state["quality_score"] = round(score, 3)
    
    # Determine if quality meets threshold
    threshold = state.get("threshold", 0.8)
    state["meets_threshold"] = score >= threshold
    
    return state


@register_tool(
    name="refine_code",
    description="Apply automatic refinements where possible"
)
def refine_code(state: dict[str, Any]) -> dict[str, Any]:
    """
    Apply automatic refinements to the code.
    
    This is a simplified refinement that tracks the refinement attempt
    and updates state for the next iteration.
    
    In a real implementation, this would use LLMs or rule-based transformations.
    """
    # Increment refinement counter
    refinement_count = state.get("refinement_count", 0) + 1
    state["refinement_count"] = refinement_count
    
    # Log refinement attempt
    refinement_log = state.get("refinement_log", [])
    refinement_log.append({
        "iteration": refinement_count,
        "issues_addressed": len(state.get("issues", [])),
        "score_before": state.get("quality_score", 0),
    })
    state["refinement_log"] = refinement_log
    
    # In a real implementation, we would:
    # 1. Parse the code AST
    # 2. Apply transformations based on suggestions
    # 3. Re-generate the code
    # For now, we simulate improvement by adjusting metrics
    
    # Simulate slight improvement (in practice, code would be modified)
    if state.get("quality_score", 0) < state.get("threshold", 0.8):
        # Mark that refinement was attempted
        state["refinement_attempted"] = True
    
    return state


# Condition functions for routing


@register_condition(
    name="should_continue",
    description="Determine if workflow should continue refining or end"
)
def should_continue(state: dict[str, Any]) -> str:
    """
    Determine next step based on quality score and iteration count.
    
    Returns:
        - "END" if quality threshold met or max iterations reached
        - "refine_code" if more refinement needed
    """
    quality_score = state.get("quality_score", 0)
    threshold = state.get("threshold", 0.8)
    iteration_count = state.get("_iteration_count", 0)
    max_iterations = state.get("max_iterations", 10)
    
    if quality_score >= threshold:
        return "END"
    
    if iteration_count >= max_iterations:
        return "END"
    
    return "refine_code"


@register_condition(
    name="check_quality_threshold",
    description="Check if quality score meets the threshold"
)
def check_quality_threshold(state: dict[str, Any]) -> str:
    """
    Simple threshold check for branching.
    
    Returns "success" if quality meets threshold, "retry" otherwise.
    """
    quality_score = state.get("quality_score", 0)
    threshold = state.get("threshold", 0.8)
    
    return "success" if quality_score >= threshold else "retry"

