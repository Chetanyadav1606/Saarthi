"""Load-balanced ticket-to-mentor allocation.

Pure, DB-free greedy assignment used by the admin "Auto-Allot" endpoint.
"""

import heapq
import uuid
from typing import Dict, List, Tuple


def balance_assignments(
    mentor_ids: List[uuid.UUID],
    initial_counts: Dict[uuid.UUID, int],
    ticket_ids: List[uuid.UUID],
) -> List[Tuple[uuid.UUID, uuid.UUID]]:
    """Assign tickets to mentors so open-ticket loads end up as balanced as possible.

    Each ticket (processed in the given order) goes to the mentor with the lowest
    current open-ticket count; ties are broken by mentor ID (ascending), keeping the
    result deterministic. Counts are updated incrementally per assignment so
    consecutive tickets never pile onto the same mentor during a tie.

    Args:
        mentor_ids: All eligible mentor IDs.
        initial_counts: Current open-ticket count per mentor (missing entries = 0).
        ticket_ids: Unassigned ticket IDs, in processing order (oldest first).

    Returns:
        List of (ticket_id, mentor_id) assignments, in ticket order.

    Raises:
        ValueError: If ticket_ids is non-empty but mentor_ids is empty.
    """
    if ticket_ids and not mentor_ids:
        raise ValueError("No mentors available to allocate tickets")

    heap = [(initial_counts.get(m, 0), m) for m in mentor_ids]
    heapq.heapify(heap)

    result: List[Tuple[uuid.UUID, uuid.UUID]] = []
    for ticket_id in ticket_ids:
        count, mentor_id = heapq.heappop(heap)
        result.append((ticket_id, mentor_id))
        heapq.heappush(heap, (count + 1, mentor_id))
    return result
