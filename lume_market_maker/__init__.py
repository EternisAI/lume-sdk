"""Backwards-compatibility shim. Use ``import lume`` instead."""

import warnings

warnings.warn(
    "The 'lume_market_maker' package has been renamed to 'lume'. "
    "Update your imports: 'from lume import ...' instead of "
    "'from lume_market_maker import ...'. "
    "This compatibility shim will be removed in a future release.",
    DeprecationWarning,
    stacklevel=2,
)

from lume import *  # noqa: F401, F403
from lume import __all__, __version__  # noqa: F811
