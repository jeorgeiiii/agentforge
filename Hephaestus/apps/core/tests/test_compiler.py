

def test_block_switches_disabled_and_pinned():
    from agentforge_core.compiler import compile_graph, validate_graph

    def graph(**extra):
        return {"nodes": [{"id": "s", "type": "start"}, {"id": "t", "type": "template", "config": {}, **extra},
                          {"id": "e", "type": "end"}],
                "edges": [{"source": "s", "target": "t"}, {"source": "t", "target": "e"}]}

    assert any("template" in e.lower() for e in validate_graph(graph()))       # unfinished settings: an error ...
    assert validate_graph(graph(disabled=True)) == []                           # ... unless the block is off
    ir = compile_graph(graph(disabled=True, pinned={"x": 1}))
    assert ir["nodes"]["t"]["disabled"] is True and ir["nodes"]["t"]["pinned"] == {"x": 1}
    plain = compile_graph({**graph(), "nodes": [{"id": "s", "type": "start"},
                                                {"id": "t", "type": "template", "config": {"template": "x"}},
                                                {"id": "e", "type": "end"}]})
    assert "disabled" not in plain["nodes"]["t"] and "pinned" not in plain["nodes"]["t"]   # hash unchanged
    start_off = {**graph(), "nodes": [{"id": "s", "type": "start", "disabled": True},
                                      {"id": "t", "type": "template", "config": {"template": "x"}}, {"id": "e", "type": "end"}]}
    assert any("start block can't be turned off" in e for e in validate_graph(start_off))
    assert any("too large" in e for e in validate_graph(graph(disabled=True, pinned={"x": "y" * 200_000})))
    assert any("true or false" in e for e in validate_graph(graph(disabled="yes")))
