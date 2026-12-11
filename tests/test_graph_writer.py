"""Focused contracts for the shared Buddy graph intent compiler."""

from typing import Literal, cast

import pytest

from apps.live_control_server.services.graph_writer import (
    CreateNamedObject,
    GraphWriteBinding,
    compile_graph_write,
)


@pytest.mark.parametrize("name, kind", [("  ", "person"), ("Witness", "unsupported")])
def test_compile_rejects_invalid_object(name, kind):
    binding = GraphWriteBinding("gm", "world", "parent", "evidence", True)
    with pytest.raises(ValueError, match="supported kind"):
        compile_graph_write(
            CreateNamedObject(cast(Literal["person", "location"], kind), name),
            binding,
            producer="test",
        )
