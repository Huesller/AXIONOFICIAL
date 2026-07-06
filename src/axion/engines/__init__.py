"""AXION V10 engine layer.

Official engine boundary:

- asset_engine: image and asset library operations.
- theme_engine: layouts, visual rules and reusable theme definitions.
- render_engine: preview/export rendering using the same output path.
- worker_engine: non-blocking long-running tasks.

Engines must not import UI modules. New code should access concrete engines
through axion.application providers or domain ports.
"""
