"""
Property-based tests for Orchestrator consensus algorithm.

Feature: fix-project-issues, Property 15: Consensus algorithm finds common elements
Validates: Requirements 6.4
"""

import pytest
from hypothesis import given, strategies as st, settings
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from orchestrator.service import AgentOrchestrator


# Strategy for generating result dictionaries
@st.composite
def result_dict(draw):
    """Generate a result dictionary with random key-value pairs."""
    num_keys = draw(st.integers(min_value=1, max_value=5))
    result = {}
    
    for _ in range(num_keys):
        key = draw(st.text(
            min_size=1, 
            max_size=20,
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='_')
        ))
        value = draw(st.one_of(
            st.text(min_size=1, max_size=50),
            st.integers(),
            st.floats(allow_nan=False, allow_infinity=False),
            st.booleans()
        ))
        result[key] = value
    
    return result


@st.composite
def results_with_common_elements(draw):
    """
    Generate a list of results that share some common elements.
    
    Returns:
        tuple: (results_list, expected_common_facts)
    """
    # Generate a base set of common facts
    num_common = draw(st.integers(min_value=1, max_value=3))
    common_facts = {}
    
    for _ in range(num_common):
        key = draw(st.text(
            min_size=1,
            max_size=15,
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), whitelist_characters='_')
        ))
        value = draw(st.one_of(
            st.text(min_size=1, max_size=30),
            st.integers(min_value=-1000, max_value=1000),
            st.booleans()
        ))
        common_facts[key] = value
    
    # Generate number of results
    num_results = draw(st.integers(min_value=2, max_value=5))
    
    # Create results that all contain the common facts
    results = []
    for _ in range(num_results):
        result = dict(common_facts)  # Start with common facts
        
        # Add some unique facts (optional)
        num_unique = draw(st.integers(min_value=0, max_value=2))
        for _ in range(num_unique):
            unique_key = draw(st.text(
                min_size=1,
                max_size=15,
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), whitelist_characters='_')
            ))
            # Make sure it's not a common key
            if unique_key not in common_facts:
                unique_value = draw(st.one_of(
                    st.text(min_size=1, max_size=30),
                    st.integers(min_value=-1000, max_value=1000)
                ))
                result[unique_key] = unique_value
        
        results.append(result)
    
    # Expected common facts are those that appear in > 50% of results
    expected_common = [f"{k}: {v}" for k, v in common_facts.items()]
    
    return results, expected_common


# Property 15: Consensus algorithm finds common elements
@pytest.mark.property_test
@settings(max_examples=100)
@given(results_data=results_with_common_elements())
def test_consensus_finds_common_elements(results_data):
    """
    Property 15: Consensus algorithm finds common elements
    
    For any set of results from concurrent execution, _find_consensus should 
    identify common facts that appear in the majority (>50%) of results.
    
    Validates: Requirements 6.4
    """
    results, expected_common_facts = results_data
    
    # Create a minimal orchestrator instance (we only need the method)
    # We don't need to initialize the full orchestrator for this unit test
    orchestrator = AgentOrchestrator(
        agent_factory=None,
        message_broker=None,
        state_manager=None
    )
    
    # Call the consensus algorithm
    consensus = orchestrator._find_consensus(results)
    
    # Verify structure of returned consensus
    assert "common_facts" in consensus, "Consensus should contain 'common_facts'"
    assert "divergent_points" in consensus, "Consensus should contain 'divergent_points'"
    assert "confidence" in consensus, "Consensus should contain 'confidence'"
    
    # Verify that all expected common facts are found
    common_facts = consensus["common_facts"]
    for expected_fact in expected_common_facts:
        assert expected_fact in common_facts, (
            f"Expected common fact '{expected_fact}' not found in consensus. "
            f"Found: {common_facts}"
        )
    
    # Verify confidence is between 0 and 1
    assert 0.0 <= consensus["confidence"] <= 1.0, (
        f"Confidence should be between 0 and 1, got {consensus['confidence']}"
    )
    
    # Verify that common facts appear in majority of results
    threshold = len(results) / 2
    for fact in common_facts:
        # Parse the fact string back to key-value
        # Fact format is "key: value"
        if ": " in fact:
            key, value = fact.split(": ", 1)
            # Count how many results contain this key-value pair
            count = sum(1 for r in results if isinstance(r, dict) and str(r.get(key)) == value)
            assert count > threshold, (
                f"Common fact '{fact}' appears in {count} results, "
                f"but threshold is {threshold}"
            )


@pytest.mark.property_test
@settings(max_examples=100)
@given(results=st.lists(result_dict(), min_size=2, max_size=10))
def test_consensus_handles_arbitrary_results(results):
    """
    Property: Consensus algorithm handles arbitrary result sets
    
    For any list of results, _find_consensus should return a valid consensus
    structure without crashing.
    """
    orchestrator = AgentOrchestrator(
        agent_factory=None,
        message_broker=None,
        state_manager=None
    )
    
    consensus = orchestrator._find_consensus(results)
    
    # Should always return valid structure
    assert isinstance(consensus, dict)
    assert "common_facts" in consensus
    assert "divergent_points" in consensus
    assert "confidence" in consensus
    assert isinstance(consensus["common_facts"], list)
    assert isinstance(consensus["divergent_points"], list)
    assert isinstance(consensus["confidence"], (int, float))
    assert 0.0 <= consensus["confidence"] <= 1.0


@pytest.mark.property_test
def test_consensus_empty_results():
    """
    Property: Consensus handles empty result list
    
    For an empty list of results, consensus should return empty common facts
    and zero confidence.
    """
    orchestrator = AgentOrchestrator(
        agent_factory=None,
        message_broker=None,
        state_manager=None
    )
    
    consensus = orchestrator._find_consensus([])
    
    assert consensus["common_facts"] == []
    assert consensus["divergent_points"] == []
    assert consensus["confidence"] == 0.0


@pytest.mark.property_test
@settings(max_examples=50)
@given(result=result_dict())
def test_consensus_single_result(result):
    """
    Property: Consensus with single result returns that result as common
    
    For a single result, all facts should be common with 100% confidence.
    """
    orchestrator = AgentOrchestrator(
        agent_factory=None,
        message_broker=None,
        state_manager=None
    )
    
    consensus = orchestrator._find_consensus([result])
    
    # All facts from single result should be common
    assert len(consensus["common_facts"]) > 0
    assert consensus["divergent_points"] == []
    assert consensus["confidence"] == 1.0


@pytest.mark.property_test
@settings(max_examples=100)
@given(
    base_result=result_dict(),
    num_copies=st.integers(min_value=2, max_value=10)
)
def test_consensus_identical_results(base_result, num_copies):
    """
    Property: Consensus with identical results has 100% confidence
    
    For any set of identical results, all facts should be common with
    100% confidence and no divergent points.
    """
    orchestrator = AgentOrchestrator(
        agent_factory=None,
        message_broker=None,
        state_manager=None
    )
    
    # Create multiple copies of the same result
    results = [dict(base_result) for _ in range(num_copies)]
    
    consensus = orchestrator._find_consensus(results)
    
    # All facts should be common
    assert len(consensus["common_facts"]) > 0
    # No divergent points when all results are identical
    assert consensus["divergent_points"] == []
    # Perfect confidence
    assert consensus["confidence"] == 1.0
