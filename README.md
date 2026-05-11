# `leettools.common`

Shared source package for infrastructure that is intended to travel between
repositories as vendored source.

## Scope

Keep code in this package when all of the following are true:

- It has value across multiple repositories.
- It does not require higher-level application context from this repo.
- Its imports can remain inside `leettools.common` plus third-party packages.

Move code out of this package when it depends on repo-local concepts such as
service routers, flow orchestration, or product-specific settings.

## Public Surface

The intended import surface for downstream repos is:

- `leettools.common.db`
- `leettools.common.logging`
- `leettools.common.utils`
- `leettools.common.web`

Subpackages may expose narrower entry points, but callers should avoid reaching
into unrelated host-repo packages from inside `common`.

## Compatibility Rules

- Preserve the vendored path as `src/leettools/common`.
- Prefer package-relative or import-root-relative imports; do not mutate
  `sys.path` based on the current repository layout.
- Keep repo-specific configuration assembly outside this package. `common`
  should accept plain arguments, dataclasses, or settings objects rather than
  high-level app context.
- When adding optional integrations, isolate them behind dedicated modules and
  document their dependency requirements.

## Release Model

This package is intended to be maintained in a standalone upstream repository
and synchronized into host repositories via `git subtree`. Generic fixes should
land upstream first whenever practical; temporary host-local patches should stay
small and be reconciled quickly to reduce subtree drift.
