"""
Auto-allot ticket balancing tests — pure-function scenarios for balance_assignments.

Run: python test_auto_allot.py
"""

import uuid


def _mentors(n: int):
    return [uuid.uuid4() for _ in range(n)]


def _counts(mentors, values):
    return {m: c for m, c in zip(mentors, values)}


def _final_counts(assignments, mentors, initial_counts):
    counts = dict(initial_counts)
    for _, mentor_id in assignments:
        counts[mentor_id] = counts.get(mentor_id, 0) + 1
    return [counts[m] for m in mentors]


def _test_balance_exact_scenario():
    """5 mentors at [3,3,3,3,4], 4 tickets -> all at [4,4,4,4,4]."""
    from app.services.ticket_allocation import balance_assignments

    mentors = _mentors(5)
    initial = _counts(mentors, [3, 3, 3, 3, 4])
    tickets = [uuid.uuid4() for _ in range(4)]
    assignments = balance_assignments(mentors, initial, tickets)
    final = _final_counts(assignments, mentors, initial)
    assert len(assignments) == 4, "all tickets assigned"
    assert final == [4, 4, 4, 4, 4], f"expected [4,4,4,4,4], got {final}"
    print("  PASS: balance_exact_scenario")


def _test_balance_odd_imbalance():
    """5 mentors at [3,3,3,3,3], 3 tickets -> 3 go up by 1, 2 don't."""
    from app.services.ticket_allocation import balance_assignments

    mentors = _mentors(5)
    initial = _counts(mentors, [3, 3, 3, 3, 3])
    tickets = [uuid.uuid4() for _ in range(3)]
    assignments = balance_assignments(mentors, initial, tickets)
    final = _final_counts(assignments, mentors, initial)
    assert len(assignments) == 3
    assert sorted(final) == [3, 3, 4, 4, 4], f"expected [3,3,4,4,4], got {final}"
    print("  PASS: balance_odd_imbalance")


def _test_balance_tie_break_by_mentor_id():
    """Equal load -> deterministic mentor ID order, not random."""
    from app.services.ticket_allocation import balance_assignments

    mentors = _mentors(3)
    initial = _counts(mentors, [0, 0, 0])
    tickets = [uuid.uuid4() for _ in range(3)]
    assignments = balance_assignments(mentors, initial, tickets)
    got = [mentor_id for _, mentor_id in assignments]
    # Each mentor picked in ID ascending order exactly once.
    assert sorted(got, key=str) == sorted(mentors, key=str)
    assert got == sorted(mentors, key=str), f"expected ID order, got {got}"
    print("  PASS: balance_tie_break_by_mentor_id")


def _test_balance_incremental_counts():
    """Consecutive tickets don't pile onto the same mentor during a tie."""
    from app.services.ticket_allocation import balance_assignments

    mentors = _mentors(2)
    initial = _counts(mentors, [0, 0])
    tickets = [uuid.uuid4() for _ in range(4)]
    assignments = balance_assignments(mentors, initial, tickets)
    final = _final_counts(assignments, mentors, initial)
    assert final == [2, 2], f"expected [2,2], got {final}"
    print("  PASS: balance_incremental_counts")


def _test_balance_zero_tickets():
    """Zero unassigned tickets -> no-op, empty result, no error."""
    from app.services.ticket_allocation import balance_assignments

    mentors = _mentors(5)
    initial = _counts(mentors, [3, 3, 3, 3, 4])
    assignments = balance_assignments(mentors, initial, [])
    assert assignments == []
    print("  PASS: balance_zero_tickets")


def _test_balance_zero_mentors():
    """Tickets but zero mentors -> clear ValueError (endpoint turns into 400)."""
    from app.services.ticket_allocation import balance_assignments

    try:
        balance_assignments([], {}, [uuid.uuid4()])
        raise AssertionError("expected ValueError for zero mentors")
    except ValueError as e:
        assert "No mentors" in str(e)
    print("  PASS: balance_zero_mentors")


def _test_balance_mentor_with_no_tickets_starts_zero():
    """Mentor missing from initial_counts is treated as load 0."""
    from app.services.ticket_allocation import balance_assignments

    mentors = _mentors(2)
    # Only mentor 0 has a count; mentor 1 missing -> treated as 0.
    initial = {mentors[0]: 5}
    tickets = [uuid.uuid4(), uuid.uuid4()]
    assignments = balance_assignments(mentors, initial, tickets)
    final = _final_counts(assignments, mentors, initial)
    assert final == [5, 2], f"expected [5,2], got {final}"
    print("  PASS: balance_mentor_with_no_tickets_starts_zero")


def run_sync():
    _test_balance_exact_scenario()
    _test_balance_odd_imbalance()
    _test_balance_tie_break_by_mentor_id()
    _test_balance_incremental_counts()
    _test_balance_zero_tickets()
    _test_balance_zero_mentors()
    _test_balance_mentor_with_no_tickets_starts_zero()


if __name__ == "__main__":
    print("=" * 50)
    print("Auto-Allot Ticket Balancing Tests")
    print("=" * 50)
    run_sync()
    print("\n" + "=" * 50)
    print("All tests passed!")
    print("=" * 50)
