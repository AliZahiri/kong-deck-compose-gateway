from __future__ import annotations

from datetime import datetime


def _time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None


def route_change_window_violations(changes: object) -> tuple[str, ...]:
    if not isinstance(changes, list) or not changes:
        return ('route_changes_must_be_a_non_empty_list',)
    violations: list[str] = []
    seen: set[str] = set()
    for position, change in enumerate(changes):
        prefix = f'change_{position}'
        if not isinstance(change, dict):
            violations.append(f'{prefix}:change_must_be_an_object')
            continue
        route = change.get('route')
        if not isinstance(route, str) or not route.strip():
            violations.append(f'{prefix}:route_is_required')
        elif route in seen:
            violations.append(f'{prefix}:route_must_be_unique')
        else:
            seen.add(route)
        start, end = _time(change.get('starts_at')), _time(change.get('ends_at'))
        if start is None or end is None:
            violations.append(f'{prefix}:window_timestamps_must_be_timezone_aware')
        elif end <= start:
            violations.append(f'{prefix}:window_must_end_after_start')
        if not isinstance(change.get('change_reference'), str) or not change['change_reference'].strip():
            violations.append(f'{prefix}:change_reference_is_required')
    return tuple(violations)
