"""Retriever contracts and shared runtime configuration."""

from .config import RetrieverConfig
from .retriever import AbstractRetriever, create_retriever

__all__ = ["AbstractRetriever", "RetrieverConfig", "create_retriever"]
