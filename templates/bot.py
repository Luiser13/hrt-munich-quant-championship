"""Edit target only. The runner handles fills and closing the last position."""

from engine.strategy import State


def target(state: State) -> int:
    """Return -1, 0 or 1 lots for state.next_bar. Return state.position to hold."""
    return 0
