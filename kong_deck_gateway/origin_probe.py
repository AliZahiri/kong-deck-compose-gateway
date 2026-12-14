from __future__ import annotations

from urllib.parse import urlparse


def origin_probe_violations(probes: object, *, maximum_timeout_seconds: int = 30) -> tuple[str, ...]:
    if not isinstance(maximum_timeout_seconds, int) or isinstance(maximum_timeout_seconds, bool) or maximum_timeout_seconds < 1:
        raise ValueError('maximum_timeout_seconds must be positive')
    if not isinstance(probes, list) or not probes:
        return ('probes_must_be_a_non_empty_list',)
    violations: list[str] = []
    seen: set[str] = set()
    for position, probe in enumerate(probes):
        prefix = f'probe_{position}'
        if not isinstance(probe, dict):
            violations.append(f'{prefix}:probe_must_be_an_object')
            continue
        service = probe.get('service')
        if not isinstance(service, str) or not service.strip():
            violations.append(f'{prefix}:service_is_required')
        elif service in seen:
            violations.append(f'{prefix}:service_must_be_unique')
        else:
            seen.add(service)
        origin = probe.get('origin')
        parsed = urlparse(origin) if isinstance(origin, str) else None
        if parsed is None or parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password:
            violations.append(f'{prefix}:origin_must_be_credential_free_https')
        sni = probe.get('sni')
        if not isinstance(sni, str) or not sni.strip() or '/' in sni or ':' in sni:
            violations.append(f'{prefix}:sni_must_be_a_host_name')
        timeout = probe.get('timeout_seconds')
        if not isinstance(timeout, int) or isinstance(timeout, bool) or not 0 < timeout <= maximum_timeout_seconds:
            violations.append(f'{prefix}:timeout_must_be_within_budget')
        if probe.get('expected_status') != 200:
            violations.append(f'{prefix}:expected_status_must_be_200')
    return tuple(violations)
