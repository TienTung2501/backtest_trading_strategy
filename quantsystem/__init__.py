"""QuantSystem package root.

Layered clean architecture packages:
- domain: business entities and core services
- application: use-cases and ports
- infrastructure: adapters (data, registry)
- interfaces: CLI and delivery mechanisms
- reporting: strategy-like report registry
"""

__version__ = "1.1.0"

__all__ = ["__version__"]


