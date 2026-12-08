"""Imports every model, so Base.metadata knows every table. Entry points (main, cli,
migrations, tests) import this module; feature code imports models from its feature."""

from app.core.base import Base

__all__ = ["Base"]
