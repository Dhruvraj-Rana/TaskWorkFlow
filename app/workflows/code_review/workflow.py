"""Code review workflow definition.

This module provides the graph definition for the code review workflow.
The workflow follows this structure:

    START
      ↓
    extract_functions
      ↓
    check_complexity
      ↓
    detect_issues
      ↓
    suggest_improvements
      ↓
    evaluate_quality
      ↓
    [Decision: quality_score >= threshold?]
      ├─ Yes → END
      └─ No → refine_code → check_complexity (loop)
"""

from app.models.graph import EdgeDefinition, GraphCreate, NodeDefinition


def create_code_review_workflow() -> GraphCreate:
    """
    Create the code review workflow graph definition.
    
    Returns:
        GraphCreate model ready to be submitted to the API
    """
    nodes = [
        NodeDefinition(
            id="extract_functions",
            tool="extract_functions",
            config={}
        ),
        NodeDefinition(
            id="check_complexity",
            tool="check_complexity",
            config={}
        ),
        NodeDefinition(
            id="detect_issues",
            tool="detect_issues",
            config={}
        ),
        NodeDefinition(
            id="suggest_improvements",
            tool="suggest_improvements",
            config={}
        ),
        NodeDefinition(
            id="evaluate_quality",
            tool="evaluate_quality",
            config={}
        ),
        NodeDefinition(
            id="refine_code",
            tool="refine_code",
            config={}
        ),
    ]
    
    edges = [
        # Linear flow through analysis
        EdgeDefinition(
            from_node="extract_functions",
            to="check_complexity"
        ),
        EdgeDefinition(
            from_node="check_complexity",
            to="detect_issues"
        ),
        EdgeDefinition(
            from_node="detect_issues",
            to="suggest_improvements"
        ),
        EdgeDefinition(
            from_node="suggest_improvements",
            to="evaluate_quality"
        ),
        # Conditional branching after quality evaluation
        EdgeDefinition(
            from_node="evaluate_quality",
            to=None,  # Target determined by condition
            condition="should_continue"
        ),
        # Loop back from refine to check_complexity
        EdgeDefinition(
            from_node="refine_code",
            to="check_complexity"
        ),
    ]
    
    return GraphCreate(
        name="code_review_workflow",
        nodes=nodes,
        edges=edges,
        entry_point="extract_functions"
    )


def create_simple_analysis_workflow() -> GraphCreate:
    """
    Create a simpler linear analysis workflow (no loop).
    
    This is useful for one-pass code analysis without refinement attempts.
    
    Returns:
        GraphCreate model ready to be submitted to the API
    """
    nodes = [
        NodeDefinition(
            id="extract_functions",
            tool="extract_functions",
            config={}
        ),
        NodeDefinition(
            id="check_complexity",
            tool="check_complexity",
            config={}
        ),
        NodeDefinition(
            id="detect_issues",
            tool="detect_issues",
            config={}
        ),
        NodeDefinition(
            id="suggest_improvements",
            tool="suggest_improvements",
            config={}
        ),
        NodeDefinition(
            id="evaluate_quality",
            tool="evaluate_quality",
            config={}
        ),
    ]
    
    edges = [
        EdgeDefinition(
            from_node="extract_functions",
            to="check_complexity"
        ),
        EdgeDefinition(
            from_node="check_complexity",
            to="detect_issues"
        ),
        EdgeDefinition(
            from_node="detect_issues",
            to="suggest_improvements"
        ),
        EdgeDefinition(
            from_node="suggest_improvements",
            to="evaluate_quality"
        ),
        # End after evaluation
        EdgeDefinition(
            from_node="evaluate_quality",
            to="END"
        ),
    ]
    
    return GraphCreate(
        name="simple_code_analysis",
        nodes=nodes,
        edges=edges,
        entry_point="extract_functions"
    )


# Sample code for testing
SAMPLE_CODE = '''
def calculate_total(items, tax_rate, discount, shipping, handling_fee, gift_wrap):
    """Calculate the total price for an order."""
    subtotal = 0
    for item in items:
        if item.get("quantity") and item.get("price"):
            subtotal += item["quantity"] * item["price"]
    
    if discount > 0:
        subtotal = subtotal - (subtotal * discount)
    
    tax = subtotal * tax_rate
    total = subtotal + tax + shipping + handling_fee
    
    if gift_wrap:
        total += 5.99
    
    return total


def process_data(data):
    result = []
    for item in data:
        if item > 0:
            if item % 2 == 0:
                result.append(item * 2)
            else:
                result.append(item * 3)
        else:
            if item == 0:
                result.append(0)
            else:
                result.append(abs(item))
    return result


def validate_user(username, password, email, age, country, terms_accepted, newsletter):
    if not username:
        return False
    if len(username) < 3:
        return False
    if not password or len(password) < 8:
        return False
    if not email or "@" not in email:
        return False
    if age < 18:
        return False
    if not terms_accepted:
        return False
    return True
'''

