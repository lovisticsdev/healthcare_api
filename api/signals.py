"""Model signal hooks for the Healthcare API.

The core validation currently lives in model/serializer validation. This module is
kept intentionally light so importing AppConfig.ready() remains safe and future
signal handlers have a conventional home.
"""
