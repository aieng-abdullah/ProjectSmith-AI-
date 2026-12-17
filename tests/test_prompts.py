"""Tests for prompt templates."""


class TestPrompts:
    """Test cases for prompt strings."""

    def test_advisor_prompt_exists(self):
        """Test that advisor_prompt is defined and non-empty."""
        from llms.prompts import advisor_prompt

        assert advisor_prompt is not None
        assert isinstance(advisor_prompt, str)
        assert len(advisor_prompt) > 0
        assert "startup advisor" in advisor_prompt.lower()

    def test_chat_prompt_exists(self):
        """Test that chat_prompt is defined and non-empty."""
        from llms.prompts import chat_prompt

        assert chat_prompt is not None
        assert isinstance(chat_prompt, str)
        assert len(chat_prompt) > 0
        assert "projectsmith" in chat_prompt.lower()

    def test_planner_prompt_exists(self):
        """Test planner_prompt has the 4 required section headers."""
        from llms.prompts import planner_prompt

        assert planner_prompt is not None
        lower = planner_prompt.lower()
        assert "## assumptions" in lower
        assert "## phases" in lower
        assert "## scope" in lower
        assert "## first 5 steps" in lower

    def test_cost_prompt_exists(self):
        """Test cost_prompt has the 4 required section headers."""
        from llms.prompts import cost_prompt

        assert cost_prompt is not None
        lower = cost_prompt.lower()
        assert "## one-time" in lower
        assert "## monthly" in lower
        assert "## free-tier path" in lower
        assert "## total (3 months)" in lower

    def test_edge_case_prompt_exists(self):
        """Test edge_case_prompt has severity/mitigation/trigger + min 6 risks."""
        from llms.prompts import edge_case_prompt

        assert edge_case_prompt is not None
        lower = edge_case_prompt.lower()
        assert "severity" in lower
        assert "mitigation" in lower
        assert "trigger signal" in lower
        assert "minimum 6 risks" in lower

    def test_doc_prompt_exists(self):
        """Test doc_prompt has all 9 PRD section headers."""
        from llms.prompts import doc_prompt

        assert doc_prompt is not None
        lower = doc_prompt.lower()
        for section in [
            "## summary",
            "## problem",
            "## assumptions",
            "## requirements",
            "## phases",
            "## cost",
            "## risks",
            "## non-goals",
            "## open questions",
        ]:
            assert section in lower, f"missing {section}"

    def test_no_full_conversation_log_lie(self):
        """D5: no prompt claims FULL CONVERSATION LOG."""
        from llms.prompts import (
            cost_prompt,
            doc_prompt,
            edge_case_prompt,
            planner_prompt,
        )

        for p in (planner_prompt, cost_prompt, edge_case_prompt, doc_prompt):
            assert "FULL CONVERSATION LOG" not in p
            assert "conversation or a single idea" in p

    def test_prompts_are_different(self):
        """Test that all prompts are different from each other."""
        from llms.prompts import (
            advisor_prompt,
            chat_prompt,
            cost_prompt,
            doc_prompt,
            edge_case_prompt,
            planner_prompt,
        )

        assert len({advisor_prompt, chat_prompt, planner_prompt, cost_prompt, edge_case_prompt, doc_prompt}) == 6
