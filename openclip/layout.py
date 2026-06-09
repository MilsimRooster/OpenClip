from __future__ import annotations


def grid_position(index: int, columns: int = 2) -> tuple[int, int]:
    safe_columns = max(1, columns)
    return index // safe_columns, index % safe_columns
