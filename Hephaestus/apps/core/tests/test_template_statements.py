"""Template blocks: $names work inside {% ... %} statements as they do inside {{ ... }} (20 Nov 2026 fix)."""

import pytest

pytest.importorskip("jinja2")

from agentforge_core.expressions import build_expression_context, render_template  # noqa: E402


def _context():
    return build_expression_context(
        run_input={"names": ["Ada Lovelace"]},
        node_outputs={"wiki_agent": {"summaries": [{"name": "Ada Lovelace", "summary": "Mathematician."},
                                                   {"name": "Alan Turing", "summary": "Computer scientist."}]}},
        labels={"wiki_agent": "Wiki Agent"}, current_input={"x": 1}, run_meta={}, now="2026-11-20T00:00:00")


def test_dollar_node_inside_for_loop():
    text = render_template('{% for s in $node["Wiki Agent"].json.summaries %}## {{ s.name }}\n{% endfor %}', _context())
    assert text == "## Ada Lovelace\n## Alan Turing\n"


def test_plain_names_still_work_and_quoted_dollars_are_kept():
    context = _context()
    assert render_template('{% for s in node["Wiki Agent"].json.summaries %}{{ s.name }};{% endfor %}', context) \
        == "Ada Lovelace;Alan Turing;"
    assert render_template('{% if "$5 price" %}kept{% endif %}', context) == "kept"


def test_dollar_input_inside_statement_does_not_shadow_legacy_input():
    context = _context()
    assert render_template("{% if $input %}step input{% endif %}", context) == "step input"
