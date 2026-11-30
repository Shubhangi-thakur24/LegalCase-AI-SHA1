"""Tests for ReAct Agent Tools and Loop."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.legal_sources.tools import (
    search_statutes,
    read_statute_section,
    lookup_statutory_crosswalk,
    StatuteHit,
    StatuteSection,
    TruncatedResponse,
    CrosswalkEntry,
)
from backend.legal_sources.agent.react_agent import run_react_loop
from backend.legal_sources.agent.schemas import Step, StepStatus, ReActState


# ============================================================================
# Tool Unit Tests
# ============================================================================

@pytest.mark.asyncio
async def test_search_statutes_returns_hits():
    """Test search_statutes returns StatuteHit list."""
    with patch("backend.legal_sources.tools.statute_search._build_adapter") as mock_adapter:
        mock_adapter_instance = AsyncMock()
        mock_adapter.return_value = mock_adapter_instance
        
        mock_page = MagicMock()
        mock_page.results = [
            MagicMock(
                source_document_id="open:statute:ind_central_2023_01_sec_480_p0",
                title="BNSS 2023 — Section 480",
                provision_reference="Section 480",
                excerpt="When bail may be taken...",
                document_date="2023",
            )
        ]
        mock_adapter_instance.search.return_value = mock_page
        
        hits = await search_statutes("BNSS bailable offence")
        
        assert len(hits) == 1
        assert isinstance(hits[0], StatuteHit)
        assert hits[0].act_id == "central_2023_01"  # extracted from ind_central_2023_01


@pytest.mark.asyncio
async def test_read_statute_section_full_text():
    """Test read_statute_section returns full text for short sections."""
    with patch("backend.legal_sources.tools.statute_read._build_adapter") as mock_adapter:
        mock_adapter_instance = AsyncMock()
        mock_adapter.return_value = mock_adapter_instance
        
        # Mock search
        mock_page = MagicMock()
        mock_page.results = [
            MagicMock(source_document_id="open:statute:bnss_2023_s480", provision_reference="Section 480")
        ]
        mock_adapter_instance.search.return_value = mock_page
        
        # Mock get_document
        mock_detail = MagicMock()
        mock_detail.title = "BNSS 2023"
        mock_detail.provision_reference = "Section 480"
        mock_detail.document_date = "2023"
        mock_detail.raw_metadata = {}
        mock_adapter_instance.get_document.return_value = mock_detail
        
        # Mock get_content - short text
        mock_content = MagicMock()
        mock_content.text = "Short section text."
        mock_adapter_instance.get_content.return_value = mock_content
        
        result = await read_statute_section("bnss-2023", "480")
        
        assert isinstance(result, StatuteSection)
        assert result.text == "Short section text."
        assert not isinstance(result, TruncatedResponse)


@pytest.mark.asyncio
async def test_read_statute_section_truncated():
    """Test read_statute_section returns TruncatedResponse for long sections."""
    with patch("backend.legal_sources.tools.statute_read._build_adapter") as mock_adapter:
        mock_adapter_instance = AsyncMock()
        mock_adapter.return_value = mock_adapter_instance
        
        # Mock search
        mock_page = MagicMock()
        mock_page.results = [
            MagicMock(source_document_id="open:statute:bnss_2023_s480", provision_reference="Section 480")
        ]
        mock_adapter_instance.search.return_value = mock_page
        
        # Mock get_document
        mock_detail = MagicMock()
        mock_detail.title = "BNSS 2023"
        mock_detail.provision_reference = "Section 480"
        mock_detail.document_date = "2023"
        mock_detail.raw_metadata = {}
        mock_adapter_instance.get_document.return_value = mock_detail
        
        # Mock get_content - long text exceeding budget
        long_text = "A" * 10000  # Exceeds 8000 budget
        mock_content = MagicMock()
        mock_content.text = long_text
        mock_adapter_instance.get_content.return_value = mock_content
        
        result = await read_statute_section("bnss-2023", "480")
        
        assert isinstance(result, TruncatedResponse)
        assert result.truncated is True
        assert result.retrieved_up_to
        assert result.partial_text


def test_lookup_statutory_crosswalk_old_to_new():
    """Test crosswalk lookup from old (CrPC) to new (BNSS)."""
    result = lookup_statutory_crosswalk("CrPC", "437")
    
    assert result is not None
    assert isinstance(result, CrosswalkEntry)
    assert result.source_statute == "CrPC"
    assert result.source_section == "437"
    assert result.target_statute == "BNSS"
    assert result.target_section == "480"
    assert result.equivalence == "near-identical"


def test_lookup_statutory_crosswalk_new_to_old():
    """Test crosswalk lookup from new (BNSS) to old (CrPC).
    
    When looking up BNSS 480, it returns the inverted mapping:
    source=BNSS 480 -> target=CrPC 437
    
    Note: The function returns the mapping with source=BNSS (the statute you looked up)
    """
    result = lookup_statutory_crosswalk("BNSS", "480")
    
    assert result is not None
    assert isinstance(result, CrosswalkEntry)
    # The function returns inverted mapping: source=the statute you queried, target=the other
    assert result.source_statute == "BNSS"
    assert result.source_section == "480"
    assert result.target_statute == "CrPC"
    assert result.target_section == "437"


def test_lookup_statutory_crosswalk_not_found():
    """Test crosswalk returns None for unknown sections."""
    result = lookup_statutory_crosswalk("IPC", "9999")
    assert result is None


# ============================================================================
# Agent Loop Integration Tests
# ============================================================================

async def _mock_async_return(value):
    """Helper to create async mock return."""
    return value


@pytest.mark.asyncio
async def test_react_loop_emits_step_events():
    """Test run_react_loop emits step events in correct order."""
    # Create a mock crosswalk entry that matches what the real function returns
    mock_crosswalk = CrosswalkEntry(
        source_statute="BNSS",
        source_section="480",
        target_statute="CrPC",
        target_section="437",
        offense_title="When bail may be taken",
        hindi_title="गैर-जमानती अपराधों में जमानत",
        category="Bail Provisions",
        key_ingredients=["Discretion to grant bail"],
        equivalence="near-identical",
    )
    
    # Mock the sync function in the tools module where it is actually defined
    # The react_agent uses asyncio.to_thread(lookup_statutory_crosswalk, ...)
    with patch("backend.legal_sources.agent.react_agent.search_statutes", 
               new=AsyncMock(return_value=[
                   StatuteHit(
                       act_id="bnss-2023",
                       act_title="BNSS 2023",
                       section="480",
                       section_title="When bail may be taken",
                       snippet="When bail may be taken...",
                       source_document_id="statute:bnss_2023_s480",
                   )
               ])):
        
        with patch("backend.legal_sources.agent.react_agent.read_statute_section",
                   new=AsyncMock(return_value=StatuteSection(
                       act_id="bnss-2023",
                       act_title="BNSS 2023",
                       section="480",
                       section_title="When bail may be taken",
                       text="Full section text about bail.",
                       source_document_id="statute:bnss_2023_s480",
                   ))):
            
            # Mock the sync lookup_statutory_crosswalk function in the tools module
            with patch("backend.legal_sources.tools.crosswalk.lookup_statutory_crosswalk",
                       return_value=mock_crosswalk):
                
                events = []
                async for event in run_react_loop("BNSS bailable offence", max_rounds=3):
                    events.append(event)
                
                # Check step events
                step_events = [e for e in events if e.startswith("event: step")]
                assert len(step_events) >= 8  # 8 steps in 3-round loop
                
                # Check step sequence
                step_labels = []
                for e in step_events:
                    import json
                    data = json.loads(e.split("data: ")[1].split("\n")[0])
                    step_labels.append(data["label"])
                
                assert "Reading your question" in step_labels
                assert "Thinking" in step_labels
                assert "Looking up relevant statutes" in step_labels
                assert "Reading the sections" in step_labels
                assert "Looking up crosswalk mappings" in step_labels
                assert "Thinking (round 2)" in step_labels
                assert "Thinking (round 3)" in step_labels
                assert "Synthesizing answer" in step_labels
                
                # Check source events
                source_events = [e for e in events if e.startswith("event: source")]
                assert len(source_events) >= 1
                
                # Check delta events
                import json
                import json
                import json
                import json
                delta_events = [e for e in events if e.startswith("event: delta")]
                assert len(delta_events) >= 1
                
                # Check suggestions
                suggestion_events = [e for e in events if e.startswith("event: suggestions")]
                assert len(suggestion_events) == 1
                
                # Check done event
                done_events = [e for e in events if e.startswith("event: done")]
                assert len(done_events) == 1


@pytest.mark.asyncio
async def test_react_loop_no_results():
    """Test run_react_loop handles no search results."""
    with patch("backend.legal_sources.agent.react_agent.search_statutes",
               new=AsyncMock(return_value=[])):
        
        events = []
        async for event in run_react_loop("unknown query", max_rounds=3):
            events.append(event)
        
        # Should emit done with no results message
        done_events = [e for e in events if e.startswith("event: done")]
        assert len(done_events) == 1
        import json
        data = json.loads(done_events[0].split("data: ")[1].split("\n")[0])
        assert data["status"] == "complete"
        assert "No relevant statutes found" in data["message"]


@pytest.mark.asyncio
async def test_react_loop_truncation_disclosure():
    """Test run_react_loop includes truncation disclosure in answer."""
    with patch("backend.legal_sources.agent.react_agent.search_statutes",
               new=AsyncMock(return_value=[
                   StatuteHit(
                       act_id="bnss-2023",
                       act_title="BNSS 2023",
                       section="480",
                       section_title="When bail may be taken",
                       snippet="...",
                       source_document_id="statute:bnss_2023_s480",
                   )
               ])):
        
        with patch("backend.legal_sources.agent.react_agent.read_statute_section",
                   new=AsyncMock(return_value=TruncatedResponse(
                       truncated=True,
                       retrieved_up_to="sub-section (1)",
                       remaining_subsections="(2), (3)",
                       partial_text="Partial text...",
                       act_id="bnss-2023",
                       act_title="BNSS 2023",
                       section="480",
                       section_title="When bail may be taken",
                       source_document_id="statute:bnss_2023_s480",
                   ))):
            
            with patch("backend.legal_sources.tools.crosswalk.lookup_statutory_crosswalk",
                       return_value=None):
                
                events = []
                async for event in run_react_loop("BNSS 480", max_rounds=3):
                    events.append(event)
                
                # Check delta events contain truncation notice
                import json
                delta_events = [e for e in events if e.startswith("event: delta")]
                delta_text = "".join([
                    json.loads(e.split("data: ")[1].split("\n")[0])["text"] 
                    for e in delta_events
                ])
                
                assert "truncated" in delta_text.lower() or "retrieved up to" in delta_text.lower()




