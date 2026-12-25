![ContractLens — Oncilla Digital Archive, illustrative cover](docs/brand/cover.jpg)

**[Interactive sample report](https://oncillaa.github.io/contractlens/index.html)** · **[Download release v0.2.0](https://github.com/Oncillaa/contractlens/releases/tag/v0.2.0)** · [CI tests](https://github.com/Oncillaa/contractlens/actions/workflows/test.yml)

# ContractLens

**Catch client-facing API changes before a release.** Compare two local OpenAPI contracts and see which old requests may stop working, which responses old clients may not understand, and what needs human review. Python 3.10+; zero runtime dependencies. [По-русски →](README.ru.md)

[Portable startup instructions (Windows/Linux)](START-HERE.md)

## Visual report

![Real desktop screenshot of the bundled synthetic example](docs/screenshot.png)

Generate a standalone HTML file and open it in your browser:

```sh
python -m contractlens examples/catalog-v1.json examples/catalog-v2.json --format html --fail-on never > report.html
```

Filter findings by severity, search rules/names/paths, and review the exact counts even offline. The HTML report uses the same analysis and exit thresholds as the terminal and JSON output; it contains no external assets, analytics or remote requests. [Download the included sample HTML](examples/report.html) and open it locally, or view the [mobile screenshot](docs/screenshot-mobile.png). All screenshots are from the actual generated report using bundled fictional inputs. Review real input-derived report content before sharing.

## Try it in 20 seconds

From the repository root, no install required:

```sh
python -m contractlens examples/catalog-v1.json examples/catalog-v2.json
```

The example intentionally returns **1**. The route is unchanged, but the new limit rejects requests from 51 to 100. Its response can now return a state an old client may never have seen.

```text
ContractLens  |  2 breaking · 1 review · 0 info

[BREAKING] GET /items  (schema.bound)
  maximum: 100 → 50.
[BREAKING] GET /items  (schema.enum)
  Allowed values changed: ["ready","waiting"] → ["ready","waiting","archived"].
[REVIEW] GET /items  (response.status)
  Documented status '429' added; check client handling.
```

The actual report points to each field: [full output](examples/report.txt) · [before](examples/catalog-v1.json) · [after](examples/catalog-v2.json).

## Use in CI

```sh
# Report without failing on findings
python -m contractlens old.json new.json --format json --fail-on never > changes.json

# Gate on breaking changes and manual-review items
python -m contractlens old.json new.json --fail-on review

# Optional: install from this checkout for a console entry point
python -m pip install .
contractlens --version
```

| Exit | Meaning |
|:---:|---|
| 0 | No finding met the threshold. Not proof of compatibility. |
| 1 | At least one finding met the threshold. Default: breaking. |
| 2 | Bad arguments, unreadable/unsupported input, or comparison limit reached. |

Even `--fail-on never` returns 2 on input errors. JSON output contains `report_version`, `summary` and `findings`. Each item has a level, rule, operation, semantic location and explanation. Locations use JSON Pointer escaping; parameters use location/name instead of an array position. Removed items point into the old contract. Reports can include enum values and parameter names: check before sharing.

## What the rules mean

| Change | Request: client sends | Response: client receives |
|---|---|---|
| Add a required field | Breaking: old request may omit it | Info: stronger presence guarantee |
| Remove a required field | Info: accepts more requests | Breaking: client may assume the field exists |
| Shrink allowed enum/type domain | Breaking | Info |
| Relax a length, numeric or collection bound | Info | Breaking: newly allowed output |
| Add/remove a response status or media type | Not applicable | Review: fallback and negotiation vary |

Designed for single-document OpenAPI **3.0.x / 3.1.x** JSON. Checks route+method, body presence, request content types, parameter presence/encoding and path-level overrides, response codes/types, object properties, required lists, array items, enums, types, nullable 3.0 fields, numeric bounds (including exclusive bounds), item/property counts and string lengths. Handles ordinary local JSON Pointer refs, including recursive component schemas. Changed security declarations and operation IDs trigger review. No telemetry, service credentials or network access.

### Boundaries, on purpose

- A tighter bound might be redundant under an enum, an API might already reject undocumented data, and a tolerant client might ignore new outputs. Individual rules flag risks, not mathematical proof about the accepted value sets or deployed traffic.
- Changed patterns, formats, composition and other unmodeled schema keywords are flagged for **review**, not interpreted. A reference inside an opaque keyword can require review even when the visible text is unchanged. Indirect changes inside unsupported structures (e.g. response headers and callbacks) are not tracked.
- Read-only/write-only flags apply directionally to declared properties. Additions/removals of declared properties trigger review because open objects, strict decoders and generated code behave differently. Server defaults, annotations and SDK implementation details cannot be inferred. No route rename guessing, API calls, YAML, 3.2, or full OpenAPI meta-schema validation.
- Integral decimal/exponent literals are parsed as exact integers. Nonintegral decimal literals that would silently lose precision when parsed as a float are rejected (exit 2). Inputs are capped at 8 MiB each; reference depth, schema nesting and traversal are bounded. External refs are never fetched; unresolved references on compared fields or operations trigger review. Use self-contained exports for best coverage.

## Check the implementation

```sh
python -m unittest discover -s tests -v
```

Tests cover directionality, both schema dialects, recursive and escaped refs, read/write projections, enum numeric equality, path parameter overrides, partial coverage, CLI exit codes, strict JSON parsing and the golden report.

See [OpenAPI 3.0](https://spec.openapis.org/oas/v3.0.4.html) and [3.1](https://spec.openapis.org/oas/v3.1.1.html) for the contract semantics. Need a mature, broader checker or YAML support? See [oasdiff](https://github.com/oasdiff/oasdiff). ContractLens is an independent, smaller Python implementation for teams that want to inspect or adapt the rules locally.

[MIT license](LICENSE).
