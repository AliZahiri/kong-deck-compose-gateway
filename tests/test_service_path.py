import unittest
from kong_deck_gateway.service_path import service_path_violations
class ServicePathContractTests(unittest.TestCase):
    def test_canonical_path_passes(self): self.assertEqual((), service_path_violations([{'name':'catalog','path':'/v1/catalog'}]))
    def test_ambiguous_path_and_duplicate_name_fail(self):
        violations = service_path_violations([{'name':'catalog','path':'/v1/../admin'}, {'name':'catalog','path':'/v1'}])
        self.assertIn('service_0:path_must_be_canonical_and_absolute', violations); self.assertIn('service_1:name_must_be_unique', violations)

    def test_encoded_ambiguous_paths_fail(self):
        services = [
            {'name': 'authority', 'path': '//internal.example/v1'},
            {'name': 'traversal', 'path': '/v1/%2e%2e/admin'},
            {'name': 'query', 'path': '/v1%3Fdebug=1'},
            {'name': 'space', 'path': '/v1%20catalog'},
            {'name': 'backslash', 'path': '/v1%5Cadmin'},
        ]
        violations = service_path_violations(services)
        for position in range(len(services)):
            self.assertIn(f'service_{position}:path_must_be_canonical_and_absolute', violations)
