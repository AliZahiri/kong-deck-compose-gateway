# Add gateway origin probe contract

<!-- daily-pr-task: gateway-origin-probe-contract -->

A gateway health probe must identify the intended origin without weakening TLS or accepting ambiguous host metadata. This offline contract validates an HTTPS origin URL, an explicit SNI name, a bounded timeout, and an expected success status. It does not resolve DNS or contact the upstream.

## Portfolio Value

Adds a reviewable origin-health contract for gateway promotion and makes credential-free HTTPS probing an explicit safety property.

## Validation

Run python3 -m unittest discover -s tests and confirm credential-free HTTPS probes with explicit SNI, HTTP 200, and bounded timeouts pass while unsafe probes fail.
