from __future__ import annotations

import unittest

from cas9scope_mapping.duplex import MAX_OPTIMAL_TRACEBACKS, _Cell, _optimal_path_count, _put, _tracebacks


def unrestricted_legal_dag(n: int, m: int):
    """Deterministic test DAG containing every legal P/G/T path for a grid.

    Scores are deliberately equal in this traceback-layer fixture. Every edge
    obeys the production state transition contract, including no G↔T switch.
    This is not presented as an end-to-end production-DP sequence fixture.
    """
    cells = {(0, 0, "P"): _Cell(0, (), 1)}
    for i in range(n + 1):
        for j in range(m + 1):
            if (i, j) == (0, 0):
                continue
            for state in "PGT":
                if state == "P" and i and j:
                    preds = tuple((i - 1, j - 1, previous) for previous in "PGT" if (i - 1, j - 1, previous) in cells)
                elif state == "G" and i:
                    preds = tuple((i - 1, j, previous) for previous in "PG" if (i - 1, j, previous) in cells)
                elif state == "T" and j:
                    preds = tuple((i, j - 1, previous) for previous in "PT" if (i, j - 1, previous) in cells)
                else:
                    preds = ()
                if preds:
                    cells[(i, j, state)] = _Cell(0, preds, sum(cells[p].optimal_path_count for p in preds))
    return cells


def endpoint_subset_for_count(cells, target_count: int):
    """Choose disjoint endpoint state nodes whose represented path counts sum exactly."""
    states = sorted(
        ((node, cell.optimal_path_count) for node, cell in cells.items() if cell.optimal_path_count <= target_count),
        key=lambda item: item[1], reverse=True,
    )
    reachable = {0: []}
    for node, count in states:
        for subtotal, nodes in list(reachable.items())[::-1]:
            total = subtotal + count
            if total <= target_count and total not in reachable:
                reachable[total] = nodes + [node]
        if target_count in reachable:
            return reachable[target_count]
    raise AssertionError(f"fixture cannot represent exactly {target_count} paths")


class DuplexTracebackBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = unrestricted_legal_dag(8, 13)  # 378 potential cells; well below the 100,000 DP cap.

    def test_exact_9999_and_10000_traceback_fixtures(self):
        for count in (9_999, 10_000):
            with self.subTest(count=count):
                ends = endpoint_subset_for_count(self.cells, count)
                self.assertEqual(_optimal_path_count(self.cells, ends), count)
                actual = sum(1 for _ in _tracebacks(self.cells, ends, list(range(1, 9)), list(range(13, 0, -1)), "A" * 8, "T" * 13, count))
                self.assertEqual(actual, count)

    def test_10001st_traceback_overflows_without_silent_truncation(self):
        ends = endpoint_subset_for_count(self.cells, 10_001)
        self.assertEqual(_optimal_path_count(self.cells, ends), 10_001)
        emitted = 0
        with self.assertRaisesRegex(RuntimeError, "traceback"):
            for _ in _tracebacks(self.cells, ends, list(range(1, 9)), list(range(13, 0, -1)), "A" * 8, "T" * 13, 10_000):
                emitted += 1
        self.assertEqual(emitted, 10_000)

    def test_dp_path_count_saturates_at_budget_plus_one_without_changing_predecessors(self):
        cells = {
            (0, 0, "P"): _Cell(0, (), 6_000),
            (0, 1, "T"): _Cell(0, (), 6_000),
        }
        _put(cells, (1, 1, "P"), [(4, ((0, 0, "P"),)), (4, ((0, 1, "T"),))])
        cell = cells[(1, 1, "P")]
        self.assertEqual(cell.score, 4)
        self.assertEqual(set(cell.predecessors), {(0, 0, "P"), (0, 1, "T")})
        self.assertEqual(cell.optimal_path_count, MAX_OPTIMAL_TRACEBACKS + 1)


if __name__ == "__main__":
    unittest.main()
