"""eikomatrix_qr — QR Code (ISO/IEC 18004, ISO/IEC 23941) encoder and decoder.

The compiled extension module lives in ``eikomatrix_qr.eikomatrix_qr``; this
package re-exports its public API (``make``, ``make_micro``, ``make_rmqr``,
``make_structured``, ``QrCode``, ``Decoded``, ``Segment``,
``StructuredAppend`` and ``QrError``).
"""

from .eikomatrix_qr import *  # noqa: F403
from . import eikomatrix_qr

__doc__ = eikomatrix_qr.__doc__
if hasattr(eikomatrix_qr, "__all__"):
    __all__ = eikomatrix_qr.__all__
