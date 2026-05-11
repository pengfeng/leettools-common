"""Shared infrastructure intended to be vendored across repositories.

`leettools.common` contains low-level utilities, schemas, and integration
primitives that do not depend on the higher-level app, flow, or service
packages in this repository.

When this package is consumed as a subtree in another repository, keep the
import root stable as `leettools.common` and treat the subpackages below as
the supported public surface:

- `leettools.common.db`: storage contracts and shared schema helpers
- `leettools.common.logging`: process-local event logging utilities
- `leettools.common.utils`: reusable utility helpers
- `leettools.common.web`: generic web scraping and retrieval primitives
"""

from . import exceptions

__all__ = ["exceptions"]
