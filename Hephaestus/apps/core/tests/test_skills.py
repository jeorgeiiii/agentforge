"""Skills (SKILL.md): the file format, the two modes, and the use_skill tool."""
import pytest

from agentforge_core.skills import (SKILL_TOOL, check, choices, instructions, parse_skill_md, read, slug,
                                    to_skill_md, tool_definition)

FILE = """---
name: invoice-disputes
description: >-
  Use when a customer says an invoice is wrong:
  wrong amount, double charge, or missing discount.
license: Apache-2.0
---

# Invoice disputes

1. Find the order first.
2. Never promise a refund.
"""


def test_reads_a_standard_skill_md_file():
    skill = parse_skill_md(FILE)
    assert skill["name"] == "invoice-disputes"
    assert skill["description"] == ("Use when a customer says an invoice is wrong: wrong amount, double charge, or "
                                    "missing discount.")
    assert skill["body"].startswith("# Invoice disputes") and "Never promise a refund." in skill["body"]
    plain = parse_skill_md("---\nname: 'tidy-data'\ndescription: \"Cleans: tables\"\n---\nSteps")
    assert plain == {"name": "tidy-data", "description": "Cleans: tables", "body": "Steps"}
    with pytest.raises(ValueError, match="front matter"):
        parse_skill_md("# no front matter here")


def test_writing_and_reading_back_gives_the_same_skill():
    text = to_skill_md("invoice-disputes", "Use when: a customer # disputes - 'quotes' too", "1. Step\n2. Step")
    assert parse_skill_md(text) == {"name": "invoice-disputes",
                                    "description": "Use when: a customer # disputes - 'quotes' too",
                                    "body": "1. Step\n2. Step"}


def test_names_and_limits():
    assert slug("Invoice Disputes!!  (EU)") == "invoice-disputes-eu"
    assert check("invoice-disputes", "When ...", "Do X") == []
    problems = " ".join(check("Bad Name", "", "x" * 40_000))
    assert "lower-case" in problems and "description" in problems and "too long" in problems


SKILLS = [{"name": "greet", "description": "Use to greet.", "body": "Say hello warmly.", "mode": "always"},
          {"name": "refunds", "description": "Use for refund questions.", "body": "Check the policy.", "mode": "when_needed"}]


def test_always_skills_are_given_in_full_and_the_others_are_offered_by_name():
    messages = instructions(SKILLS)
    assert "Say hello warmly." in messages[0]
    assert "refunds: Use for refund questions." in messages[1] and "Check the policy." not in messages[1]
    tool = tool_definition(SKILLS)
    assert tool["function"]["name"] == SKILL_TOOL
    assert tool["function"]["parameters"]["properties"]["name"]["enum"] == ["refunds"]
    assert tool_definition([SKILLS[0]]) is None            # only "always" skills: no tool needed


def test_use_skill_returns_only_this_agents_skills():
    assert "Check the policy." in read(SKILLS, {"name": "refunds"})
    with pytest.raises(ValueError, match="greet, refunds"):
        read(SKILLS, {"name": "someone-elses-skill"})


def test_the_blocks_choice_is_cleaned():
    assert choices({"skills": [{"id": 3, "mode": "always"}, {"id": 4}, {"id": "5"}, {"id": True}, "x",
                               {"id": 6, "mode": "weird"}]}) == [
        {"id": 3, "mode": "always"}, {"id": 4, "mode": "when_needed"}, {"id": 6, "mode": "when_needed"}]
