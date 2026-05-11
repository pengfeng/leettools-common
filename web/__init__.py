"""Generic web-facing primitives shared across projects.

The modules here deliberately avoid dependencies on repo-specific context
objects. Host projects should adapt their own configuration and orchestration
layers on top of these building blocks.
"""

from .web_scraper import WebScraper

__all__ = ["WebScraper"]
