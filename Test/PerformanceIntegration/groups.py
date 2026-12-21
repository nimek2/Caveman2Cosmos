"""Expand the nine simulation controls into the actual DLL bit positions."""
import ast
from pathlib import Path


def player_masks(root):
    source = (Path(root) / 'Assets/Python/BUG/PerformanceOptions.py').read_text('latin1')
    groups, = [ast.literal_eval(stmt.value) for stmt in ast.parse(source).body
               if isinstance(stmt, ast.Assign) and getattr(stmt.targets[0], 'id', '') == 'GROUPS']
    # Fluid is tested separately with the worker and frame pump.
    assert groups[-1] == ("FluidEndTurn", (14,))
    groups = groups[:-1]
    assert len(groups) == 9
    assert sorted(i for _, ids in groups for i in ids) == list(range(1, 14))
    bits = [sum(1 << (i - 1) for i in ids) for _, ids in groups]
    return [sum(b for i, b in enumerate(bits) if value & (1 << i)) for value in range(512)]
