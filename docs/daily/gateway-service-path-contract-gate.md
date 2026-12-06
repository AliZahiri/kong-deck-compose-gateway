# Add gateway service path contract gate

<!-- daily-pr-task: gateway-service-path-contract-gate -->

Service path rewriting can unintentionally escape an intended upstream prefix or create ambiguous route behavior. This offline gate decodes service paths and validates a single-origin canonical absolute path, rejecting authority prefixes, dot-segments, duplicate separators, query or fragment delimiters, whitespace, control characters, and backslashes before a decK configuration is promoted. It also requires unique service names. It does not contact Kong or an upstream.

## Portfolio Value

Reduces route-rewrite ambiguity by checking that service paths are canonical, bounded to their intended prefix, and uniquely attributable before gateway promotion.

## Validation

Run python3 -m unittest discover -s tests and confirm canonical absolute paths pass while duplicate names, dot-segments, duplicated slashes, or query fragments fail.
