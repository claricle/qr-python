"""claricle_qr — QR Code (ISO/IEC 18004, ISO/IEC 23941) encoder and decoder.

The compiled extension module lives in ``claricle_qr.claricle_qr``; this
package re-exports its public API (``make``, ``make_micro``, ``make_rmqr``,
``make_structured``, ``QrCode``, ``Decoded``, ``Segment``,
``StructuredAppend`` and ``QrError``).
"""

from .claricle_qr import *  # noqa: F403
from . import claricle_qr

__doc__ = claricle_qr.__doc__
if hasattr(claricle_qr, "__all__"):
    __all__ = claricle_qr.__all__
