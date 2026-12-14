import unittest

from kong_deck_gateway.origin_probe import origin_probe_violations


class OriginProbeContractTests(unittest.TestCase):
    def test_credential_free_https_probe_passes(self):
        probe = {'service': 'catalog', 'origin': 'https://origin.example/healthz', 'sni': 'origin.example', 'timeout_seconds': 5, 'expected_status': 200}
        self.assertEqual((), origin_probe_violations([probe]))

    def test_unsafe_origin_and_probe_settings_fail(self):
        probe = {'service': 'catalog', 'origin': 'http://user:pass@example', 'sni': 'origin.example/path', 'timeout_seconds': 31, 'expected_status': 204}
        violations = origin_probe_violations([probe])
        self.assertIn('probe_0:origin_must_be_credential_free_https', violations)
        self.assertIn('probe_0:sni_must_be_a_host_name', violations)
        self.assertIn('probe_0:timeout_must_be_within_budget', violations)
        self.assertIn('probe_0:expected_status_must_be_200', violations)

    def test_duplicate_service_and_invalid_policy_fail(self):
        probe = {'service': 'catalog', 'origin': 'https://origin.example', 'sni': 'origin.example', 'timeout_seconds': 5, 'expected_status': 200}
        self.assertIn('probe_1:service_must_be_unique', origin_probe_violations([probe, probe]))
        with self.assertRaises(ValueError):
            origin_probe_violations([], maximum_timeout_seconds=0)
