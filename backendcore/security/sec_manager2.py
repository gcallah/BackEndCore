"""
Deprecated: renamed to backendcore.security.sec_manager.

Importing this name still works: it is the same module object, so
`import backendcore.security.sec_manager2 as sm` and patches aimed at
`backendcore.security.sec_manager2.<name>` act on sec_manager itself.
"""
import sys
import warnings

import backendcore.security.sec_manager as _sec_manager

warnings.warn('backendcore.security.sec_manager2 is deprecated; '
              'import backendcore.security.sec_manager instead.',
              DeprecationWarning, stacklevel=2)

sys.modules[__name__] = _sec_manager
