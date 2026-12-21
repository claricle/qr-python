//! Python bindings for the `eikomatrix-qr` QR Code (ISO/IEC 18004, ISO/IEC 23941)
//! encoder and decoder.
//!
//! The extension module is a thin PyO3 shell over `eikomatrix-qr`: every
//! behavior (mode selection, error correction, mask selection, matrix
//! construction, decoding, SVG and PNG projections) comes from the Rust
//! core; this crate only converts between Python objects and the core's
//! data model.
//!
//! ```python
//! import eikomatrix_qr
//!
//! qr = eikomatrix_qr.make("HELLO WORLD")
//! qr.version, qr.width, qr.mask, qr.error_level  # 1, 21, 0, "M"
//! svg = qr.svg()                                  # SVG document string
//! png = qr.png()                                  # PNG bytes
//! qr.decode().text                                # "HELLO WORLD"
//! ```

use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList, PyString};

use ::eikomatrix_qr::{
    decode, encode_micro_segments, encode_micro_with, encode_rmqr_segments, encode_rmqr_with,
    encode_segments, encode_structured, encode_with, to_png, to_svg, ApplicationIndicator,
    DecodedSegment, EcLevel, EncodeOptions, Error, Fnc1, MicroOptions, ModuleShape, PngOptions,
    QrMatrix, RmqrOptions, RmqrSize, Segment as CoreSegment, SvgOptions, SymbolKind,
};

create_exception!(
    eikomatrix_qr,
    QrError,
    PyValueError,
    "An error from the eikomatrix-qr encoder or projection. Subclasses ValueError."
);

fn qr_error(error: Error) -> PyErr {
    QrError::new_err(error.to_string())
}

fn parse_error_level(value: &str) -> PyResult<EcLevel> {
    value.parse::<EcLevel>().map_err(|_| {
        QrError::new_err(format!(
            "unknown error correction level {value:?} (expected 'L', 'M', 'Q' or 'H')"
        ))
    })
}

fn parse_version(value: Option<i64>) -> PyResult<Option<u8>> {
    match value {
        None => Ok(None),
        Some(version) => u8::try_from(version)
            .map(Some)
            .map_err(|_| QrError::new_err(format!("invalid version {version}"))),
    }
}

fn parse_mask(value: Option<i64>) -> PyResult<Option<u8>> {
    match value {
        None => Ok(None),
        Some(mask) => u8::try_from(mask)
            .map(Some)
            .map_err(|_| QrError::new_err(format!("invalid mask {mask}"))),
    }
}

fn parse_eci(value: Option<i64>) -> PyResult<Option<u32>> {
    match value {
        None => Ok(None),
        Some(eci) => u32::try_from(eci)
            .map(Some)
            .map_err(|_| QrError::new_err(format!("invalid ECI assignment number {eci}"))),
    }
}

fn parse_border(value: Option<i64>) -> PyResult<Option<usize>> {
    match value {
        None => Ok(None),
        Some(border) => usize::try_from(border)
            .map(Some)
            .map_err(|_| QrError::new_err(format!("invalid border {border}"))),
    }
}

fn parse_scale(value: i64) -> PyResult<u32> {
    u32::try_from(value).map_err(|_| QrError::new_err(format!("invalid scale {value}")))
}

fn parse_shape(value: &str) -> PyResult<ModuleShape> {
    match value.to_ascii_lowercase().as_str() {
        "square" => Ok(ModuleShape::Square),
        "rounded" => Ok(ModuleShape::Rounded),
        "dot" => Ok(ModuleShape::Dot),
        _ => Err(QrError::new_err(format!(
            "unknown module shape {value:?} (expected 'square', 'rounded' or 'dot')"
        ))),
    }
}

fn parse_fnc1(value: Option<&str>) -> PyResult<Option<Fnc1>> {
    let Some(text) = value else {
        return Ok(None);
    };
    if text == "first" {
        return Ok(Some(Fnc1::FirstPosition));
    }
    if text.len() == 2 && text.bytes().all(|b| b.is_ascii_digit()) {
        let digits: u8 = text.parse().map_err(|_| {
            QrError::new_err(format!("invalid fnc1 application indicator {text:?}"))
        })?;
        return Ok(Some(Fnc1::SecondPosition(ApplicationIndicator::Digits(
            digits,
        ))));
    }
    let mut chars = text.chars();
    if let (Some(c), None) = (chars.next(), chars.next()) {
        if c.is_ascii_alphabetic() {
            return Ok(Some(Fnc1::SecondPosition(ApplicationIndicator::Letter(c))));
        }
    }
    Err(QrError::new_err(format!(
        "fnc1 must be 'first', a two-digit application indicator (00-99) or a single letter, got {text:?}"
    )))
}

fn parse_rmqr_size(value: Option<&Bound<'_, PyAny>>) -> PyResult<Option<RmqrSize>> {
    let Some(value) = value else {
        return Ok(None);
    };
    if let Ok(text) = value.extract::<String>() {
        return RmqrSize::all()
            .find(|size| size.name().eq_ignore_ascii_case(&text))
            .map(Some)
            .ok_or_else(|| QrError::new_err(format!("unknown rMQR size {text:?}")));
    }
    if let Ok(dimensions) = value.extract::<Vec<i64>>() {
        if dimensions.len() != 2 {
            return Err(QrError::new_err("size must be [height, width]"));
        }
        let (height, width) = (dimensions[0], dimensions[1]);
        let (Ok(height), Ok(width)) = (u8::try_from(height), u8::try_from(width)) else {
            return Err(QrError::new_err(format!(
                "unknown rMQR size {height}x{width}"
            )));
        };
        return RmqrSize::from_dimensions(height, width)
            .map(Some)
            .ok_or_else(|| QrError::new_err(format!("unknown rMQR size R{height}x{width}")));
    }
    Err(QrError::new_err(
        "size must be an rMQR size name such as 'R7x43' or a [height, width] sequence",
    ))
}

fn parse_hex_rgba(text: &str) -> Option<[u8; 4]> {
    let hex = text.strip_prefix('#')?;
    if (hex.len() != 6 && hex.len() != 8) || !hex.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    let byte = |index: usize| u8::from_str_radix(&hex[index..index + 2], 16).ok();
    match hex.len() {
        6 => Some([byte(0)?, byte(2)?, byte(4)?, 255]),
        _ => Some([byte(0)?, byte(2)?, byte(4)?, byte(6)?]),
    }
}

fn parse_rgba(value: &Bound<'_, PyAny>, name: &str) -> PyResult<[u8; 4]> {
    if let Ok(text) = value.extract::<String>() {
        if let Some(rgba) = parse_hex_rgba(&text) {
            return Ok(rgba);
        }
        return Err(QrError::new_err(format!(
            "invalid {name} colour {text:?}: expected '#rrggbb' or '#rrggbbaa'"
        )));
    }
    let components: Vec<i64> = value.extract().map_err(|_| {
        QrError::new_err(format!(
            "invalid {name} colour: expected a hex string or a tuple of 3 or 4 integers"
        ))
    })?;
    if components.len() != 3 && components.len() != 4 {
        return Err(QrError::new_err(format!(
            "invalid {name} colour: expected 3 or 4 components, got {}",
            components.len()
        )));
    }
    let mut channels = [255u8; 4];
    for (index, component) in components.iter().enumerate() {
        channels[index] = u8::try_from(*component).map_err(|_| {
            QrError::new_err(format!(
                "invalid {name} colour component {component}: expected 0..=255"
            ))
        })?;
    }
    Ok(channels)
}

/// A QR Code, Micro QR Code or rMQR symbol: the module grid plus its
/// symbol metadata.
///
/// Obtained from `eikomatrix_qr.make(...)`, `eikomatrix_qr.make_micro(...)`,
/// `eikomatrix_qr.make_rmqr(...)` or `eikomatrix_qr.make_structured(...)`;
/// instances are immutable and not constructed directly.
#[pyclass(name = "QrCode", module = "eikomatrix_qr", frozen)]
pub struct QrCode {
    matrix: QrMatrix,
}

impl QrCode {
    fn from_matrix(matrix: QrMatrix) -> Self {
        Self { matrix }
    }
}

#[pymethods]
impl QrCode {
    /// The symbol version (1-40 for QR Code, 1-4 for Micro QR).
    #[getter]
    fn version(&self) -> u8 {
        self.matrix.version()
    }

    /// The error-correction level: "L", "M", "Q" or "H"; None for Micro QR M1.
    #[getter]
    fn error_level(&self) -> Option<String> {
        self.matrix.ec_level().map(|level| level.to_string())
    }

    /// The data mask pattern number (0-7 for QR Code, 0-3 for Micro QR).
    #[getter]
    fn mask(&self) -> u8 {
        self.matrix.mask()
    }

    /// The module grid width in modules, excluding the quiet zone.
    #[getter]
    fn width(&self) -> usize {
        self.matrix.width()
    }

    /// The module grid height in modules, excluding the quiet zone.
    #[getter]
    fn height(&self) -> usize {
        self.matrix.height()
    }

    /// The quiet zone width in modules (4 for QR Code, 2 for Micro QR).
    #[getter]
    fn quiet_zone(&self) -> u8 {
        self.matrix.quiet_zone()
    }

    /// The symbol family: "qr" or "micro_qr".
    #[getter]
    fn kind(&self) -> &'static str {
        match self.matrix.kind() {
            SymbolKind::Qr => "qr",
            SymbolKind::MicroQr => "micro_qr",
            SymbolKind::Rmqr => "rmqr",
        }
    }

    /// The module grid as a list of rows of booleans (`True` = dark module).
    ///
    /// The grid excludes the quiet zone: there are `height` rows of `width`
    /// entries each. A fresh list is built on every access.
    #[getter]
    fn matrix<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let rows = PyList::empty(py);
        for row in self.matrix.rows() {
            rows.append(PyList::new(py, row.iter().copied())?)?;
        }
        Ok(rows)
    }

    /// Whether the module at `(row, column)` is dark; None when out of bounds.
    fn module(&self, row: i64, column: i64) -> Option<bool> {
        let row = usize::try_from(row).ok()?;
        let column = usize::try_from(column).ok()?;
        self.matrix.module(row, column)
    }

    /// Whether the module at `(row, column)` is dark; out-of-bounds reads False.
    fn is_dark(&self, row: i64, column: i64) -> bool {
        let Ok(row) = usize::try_from(row) else {
            return false;
        };
        let Ok(column) = usize::try_from(column) else {
            return false;
        };
        self.matrix.is_dark(row, column)
    }

    /// A compact ASCII rendering: one line per row, `#` dark and `.` light.
    fn ascii(&self) -> String {
        self.matrix.to_ascii()
    }

    /// Renders the symbol as an SVG document (`size_mm` millimetres wide).
    ///
    /// `border` is the quiet zone in modules (default: the symbol's quiet
    /// zone: 4 for QR Code, 2 for Micro QR). `dark` and `light` are the
    /// foreground/background colours (default `#000000` / `#ffffff`).
    /// `shape` is `"square"`, `"rounded"` or `"dot"` (case-insensitive).
    #[pyo3(signature = (size_mm = 32.0, border = None, dark = "#000000", light = "#ffffff", shape = "square"))]
    fn svg(
        &self,
        size_mm: f64,
        border: Option<i64>,
        dark: &str,
        light: &str,
        shape: &str,
    ) -> PyResult<String> {
        let options = SvgOptions {
            size_mm,
            border: parse_border(border)?,
            dark: dark.to_string(),
            light: light.to_string(),
            shape: parse_shape(shape)?,
        };
        Ok(to_svg(&self.matrix, &options))
    }

    /// Renders the symbol as an RGBA PNG image (`scale` pixels per module).
    ///
    /// `border` is the quiet zone in modules (default: the symbol's quiet
    /// zone). `dark` and `light` are RGBA colours: either a tuple of 3 or 4
    /// integers 0-255, or a `#rrggbb` / `#rrggbbaa` hex string (default:
    /// opaque black / opaque white).
    #[pyo3(signature = (scale = 4, border = None, dark = None, light = None))]
    fn png<'py>(
        &self,
        py: Python<'py>,
        scale: i64,
        border: Option<i64>,
        dark: Option<&Bound<'py, PyAny>>,
        light: Option<&Bound<'py, PyAny>>,
    ) -> PyResult<Bound<'py, PyBytes>> {
        let dark = match dark {
            Some(value) => parse_rgba(value, "dark")?,
            None => [0, 0, 0, 255],
        };
        let light = match light {
            Some(value) => parse_rgba(value, "light")?,
            None => [255, 255, 255, 255],
        };
        let options = PngOptions {
            scale: parse_scale(scale)?,
            border: parse_border(border)?,
            dark,
            light,
        };
        Ok(PyBytes::new(py, &to_png(&self.matrix, &options)))
    }

    /// Decodes this symbol back to its payload.
    ///
    /// Returns a `Decoded` object with the transmitted text, the decoded
    /// data segments, the ECI assignment number and FNC1 mode (if any), and
    /// the Structured Append header (if any).
    fn decode(&self) -> PyResult<Decoded> {
        decode(&self.matrix)
            .map(Decoded::from_decoded)
            .map_err(|error| QrError::new_err(error.to_string()))
    }

    /// The ASCII matrix rendering (same as `ascii()`).
    fn __str__(&self) -> String {
        self.matrix.to_ascii()
    }

    fn __repr__(&self) -> String {
        let error_level = match self.error_level() {
            Some(level) => format!("'{level}'"),
            None => "None".to_string(),
        };
        format!(
            "QrCode(kind='{}', version={}, width={}, height={}, mask={}, error_level={})",
            self.kind(),
            self.matrix.version(),
            self.matrix.width(),
            self.matrix.height(),
            self.matrix.mask(),
            error_level
        )
    }
}

/// The Structured Append header of a decoded symbol.
///
/// Returned by `Decoded.structured_append`; instances are immutable and
/// not constructed directly.
#[pyclass(name = "StructuredAppend", module = "eikomatrix_qr", frozen)]
#[derive(Clone)]
pub struct StructuredAppend {
    index: u8,
    total: u8,
    parity: u8,
}

#[pymethods]
impl StructuredAppend {
    /// Zero-based position of this symbol in the sequence.
    #[getter]
    fn index(&self) -> u8 {
        self.index
    }

    /// Total number of symbols in the sequence.
    #[getter]
    fn total(&self) -> u8 {
        self.total
    }

    /// XOR parity of all bytes of the complete message.
    #[getter]
    fn parity(&self) -> u8 {
        self.parity
    }

    fn __repr__(&self) -> String {
        format!(
            "StructuredAppend(index={}, total={}, parity={})",
            self.index, self.total, self.parity
        )
    }
}

/// A data segment: the typed input for `make_segments`,
/// `make_micro_segments` and `make_rmqr_segments`, and the element type of
/// `Decoded.segments`.
#[pyclass(name = "Segment", module = "eikomatrix_qr", frozen)]
#[derive(Clone)]
pub struct Segment {
    segment: CoreSegment,
}

fn core_segment(segment: &DecodedSegment) -> CoreSegment {
    match segment {
        DecodedSegment::Numeric(text) => CoreSegment::Numeric(text.clone()),
        DecodedSegment::Alphanumeric(text) => CoreSegment::Alphanumeric(text.clone()),
        DecodedSegment::Byte(bytes) => CoreSegment::Byte(bytes.clone()),
        DecodedSegment::Kanji(bytes) => CoreSegment::Kanji(bytes.clone()),
        DecodedSegment::Hanzi(bytes) => CoreSegment::Hanzi(bytes.clone()),
    }
}

fn segment_bytes(value: &Bound<'_, PyAny>, name: &str) -> PyResult<Vec<u8>> {
    if let Ok(text) = value.extract::<String>() {
        return Ok(text.into_bytes());
    }
    if let Ok(bytes) = value.extract::<Vec<u8>>() {
        return Ok(bytes);
    }
    if let Ok(numbers) = value.extract::<Vec<i64>>() {
        return numbers
            .iter()
            .map(|&number| {
                u8::try_from(number).map_err(|_| {
                    QrError::new_err(format!("{name} must contain integers in 0..255"))
                })
            })
            .collect();
    }
    Err(QrError::new_err(format!(
        "{name} must be bytes, a str or a sequence of integers in 0..255"
    )))
}

#[pymethods]
impl Segment {
    /// `Segment.numeric(text)` — a numeric-mode segment (characters 0-9).
    #[staticmethod]
    fn numeric(text: String) -> Self {
        Self {
            segment: CoreSegment::Numeric(text),
        }
    }

    /// `Segment.alphanumeric(text)` — an alphanumeric-mode segment.
    #[staticmethod]
    fn alphanumeric(text: String) -> Self {
        Self {
            segment: CoreSegment::Alphanumeric(text),
        }
    }

    /// `Segment.byte(data)` — a byte-mode segment. `data` is `bytes`, a
    /// `str` (encoded as UTF-8) or a sequence of integers in 0..255.
    #[staticmethod]
    fn byte(data: &Bound<'_, PyAny>) -> PyResult<Self> {
        Ok(Self {
            segment: CoreSegment::Byte(segment_bytes(data, "bytes")?),
        })
    }

    /// `Segment.kanji(data)` — a Kanji-mode segment carrying Shift JIS
    /// double-byte pairs.
    #[staticmethod]
    fn kanji(data: &Bound<'_, PyAny>) -> PyResult<Self> {
        Ok(Self {
            segment: CoreSegment::Kanji(segment_bytes(data, "bytes")?),
        })
    }

    /// `Segment.hanzi(data)` — a Hanzi-mode segment carrying GB 2312
    /// double-byte pairs.
    #[staticmethod]
    fn hanzi(data: &Bound<'_, PyAny>) -> PyResult<Self> {
        Ok(Self {
            segment: CoreSegment::Hanzi(segment_bytes(data, "bytes")?),
        })
    }

    /// Segment mode: `"numeric"`, `"alphanumeric"`, `"byte"`, `"kanji"` or
    /// `"hanzi"`.
    #[getter]
    fn mode(&self) -> &'static str {
        match &self.segment {
            CoreSegment::Numeric(_) => "numeric",
            CoreSegment::Alphanumeric(_) => "alphanumeric",
            CoreSegment::Byte(_) => "byte",
            CoreSegment::Kanji(_) => "kanji",
            CoreSegment::Hanzi(_) => "hanzi",
        }
    }

    /// Segment content: a `str` for numeric and alphanumeric segments, or
    /// the raw data `bytes` for byte, kanji and hanzi segments.
    #[getter]
    fn text<'py>(&self, py: Python<'py>) -> Bound<'py, PyAny> {
        match &self.segment {
            CoreSegment::Numeric(text) | CoreSegment::Alphanumeric(text) => {
                PyString::new(py, text).into_any()
            }
            CoreSegment::Byte(bytes) | CoreSegment::Kanji(bytes) | CoreSegment::Hanzi(bytes) => {
                PyBytes::new(py, bytes).into_any()
            }
        }
    }

    /// The segment content as a `bytes` object, for every mode.
    #[getter]
    fn bytes<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        match &self.segment {
            CoreSegment::Numeric(text) | CoreSegment::Alphanumeric(text) => {
                PyBytes::new(py, text.as_bytes())
            }
            CoreSegment::Byte(bytes) | CoreSegment::Kanji(bytes) | CoreSegment::Hanzi(bytes) => {
                PyBytes::new(py, bytes)
            }
        }
    }

    fn __repr__(&self) -> String {
        let preview = match &self.segment {
            CoreSegment::Numeric(text) | CoreSegment::Alphanumeric(text) => {
                format!("{text:?}")
            }
            CoreSegment::Byte(bytes) | CoreSegment::Kanji(bytes) | CoreSegment::Hanzi(bytes) => {
                format!("<{} bytes>", bytes.len())
            }
        };
        format!("Segment(mode='{}', text={preview})", self.mode())
    }
}

/// The decoded payload of a symbol, returned by `QrCode.decode()`.
#[pyclass(name = "Decoded", module = "eikomatrix_qr", frozen)]
pub struct Decoded {
    text: String,
    segments: Vec<DecodedSegment>,
    eci: Option<u32>,
    fnc1: Option<String>,
    structured_append: Option<StructuredAppend>,
}

impl Decoded {
    fn from_decoded(decoded: ::eikomatrix_qr::Decoded) -> Self {
        let fnc1 = decoded.fnc1.map(|fnc1| match fnc1 {
            Fnc1::FirstPosition => "first".to_string(),
            Fnc1::SecondPosition(indicator) => indicator.to_string(),
        });
        Self {
            text: decoded.text,
            segments: decoded.segments,
            eci: decoded.eci,
            fnc1,
            structured_append: decoded.structured_append.map(|header| StructuredAppend {
                index: header.index,
                total: header.total,
                parity: header.parity,
            }),
        }
    }
}

#[pymethods]
impl Decoded {
    /// The transmitted text.
    #[getter]
    fn text(&self) -> &str {
        &self.text
    }

    /// The decoded data segments in stream order.
    #[getter]
    fn segments(&self) -> Vec<Segment> {
        self.segments
            .iter()
            .map(|segment| Segment {
                segment: core_segment(segment),
            })
            .collect()
    }

    /// The last ECI assignment number encountered, if any.
    #[getter]
    fn eci(&self) -> Option<u32> {
        self.eci
    }

    /// `"first"` for FNC1 in first position, or the Application Indicator
    /// string for FNC1 in second position; `None` when the symbol has no
    /// FNC1.
    #[getter]
    fn fnc1(&self) -> Option<&str> {
        self.fnc1.as_deref()
    }

    /// The `StructuredAppend` header when this is a Structured Append
    /// symbol, else `None`.
    #[getter]
    fn structured_append(&self) -> Option<StructuredAppend> {
        self.structured_append.clone()
    }

    fn __repr__(&self) -> String {
        let eci = match self.eci {
            Some(eci) => eci.to_string(),
            None => "None".to_string(),
        };
        format!(
            "Decoded(text={:?}, eci={eci}, fnc1={:?}, segments={})",
            self.text,
            self.fnc1,
            self.segments.len()
        )
    }
}

/// Encodes `text` as a QR Code symbol.
///
/// `error` is the error-correction level: "L", "M", "Q" or "H"
/// (case-insensitive; default "M"). `version` fixes the symbol version 1-40
/// (default: the smallest version that fits). `mask` fixes the data mask
/// 0-7 (default: the lowest-penalty mask). `eci` adds an ECI assignment
/// number. `fnc1` applies FNC1: `"first"` for FNC1 in first position, or a
/// two-digit Application Indicator (`"00"`-`"99"`) / single ASCII letter
/// for FNC1 in second position.
///
/// Raises `QrError` (a subclass of `ValueError`) when the options or the
/// input are invalid.
#[pyfunction]
#[pyo3(signature = (text, error = "m", version = None, mask = None, eci = None, fnc1 = None))]
fn make(
    text: &str,
    error: &str,
    version: Option<i64>,
    mask: Option<i64>,
    eci: Option<i64>,
    fnc1: Option<&str>,
) -> PyResult<QrCode> {
    let options = EncodeOptions {
        ec_level: parse_error_level(error)?,
        version: parse_version(version)?,
        mask: parse_mask(mask)?,
        eci: parse_eci(eci)?,
        fnc1: parse_fnc1(fnc1)?,
    };
    encode_with(text, &options)
        .map(QrCode::from_matrix)
        .map_err(qr_error)
}

/// Encodes `text` as a Micro QR Code symbol (M1-M4).
///
/// `error` is the error-correction level ("L", "M", "Q" or "H"); None
/// selects the version default (none for M1, "L" for M2-M4). `version`
/// fixes the symbol version 1-4 (M1-M4); `mask` fixes the data mask 0-3.
///
/// Raises `QrError` (a subclass of `ValueError`) when the options or the
/// input are invalid.
#[pyfunction]
#[pyo3(signature = (text, error = None, version = None, mask = None))]
fn make_micro(
    text: &str,
    error: Option<&str>,
    version: Option<i64>,
    mask: Option<i64>,
) -> PyResult<QrCode> {
    let options = MicroOptions {
        ec_level: error.map(parse_error_level).transpose()?,
        version: parse_version(version)?,
        mask: parse_mask(mask)?,
    };
    encode_micro_with(text, &options)
        .map(QrCode::from_matrix)
        .map_err(qr_error)
}

/// Encodes `text` as an rMQR symbol (ISO/IEC 23941).
///
/// `error` is the error-correction level: "M" (default) or "H". `size`
/// fixes the symbol size as a name such as "R7x43" (case-insensitive) or a
/// `(height, width)` sequence; default: the smallest-area size that fits.
/// `eci` adds an ECI assignment number and `fnc1` applies FNC1 as for
/// `make`.
///
/// Raises `QrError` (a subclass of `ValueError`) when the options or the
/// input are invalid.
#[pyfunction]
#[pyo3(signature = (text, error = None, size = None, eci = None, fnc1 = None))]
fn make_rmqr(
    text: &str,
    error: Option<&str>,
    size: Option<&Bound<'_, PyAny>>,
    eci: Option<i64>,
    fnc1: Option<&str>,
) -> PyResult<QrCode> {
    let options = RmqrOptions {
        ec_level: match error {
            Some(level) => parse_error_level(level)?,
            None => EcLevel::M,
        },
        size: parse_rmqr_size(size)?,
        eci: parse_eci(eci)?,
        fnc1: parse_fnc1(fnc1)?,
    };
    encode_rmqr_with(text, &options)
        .map(QrCode::from_matrix)
        .map_err(qr_error)
}

/// Encodes `text` as a Structured Append sequence of `symbols` QR Codes.
///
/// `symbols` is the number of symbols in the sequence (1-16); the text is
/// split evenly across them and each symbol carries its Structured Append
/// header. The remaining options are as for `make`. Returns a list of
/// `QrCode`.
///
/// Raises `QrError` (a subclass of `ValueError`) when the options or the
/// input are invalid.
#[pyfunction]
#[pyo3(signature = (text, symbols, error = None, version = None, mask = None, eci = None, fnc1 = None))]
fn make_structured(
    text: &str,
    symbols: i64,
    error: Option<&str>,
    version: Option<i64>,
    mask: Option<i64>,
    eci: Option<i64>,
    fnc1: Option<&str>,
) -> PyResult<Vec<QrCode>> {
    let symbols = u8::try_from(symbols).map_err(|_| {
        QrError::new_err(format!("invalid structured append symbol count {symbols}"))
    })?;
    let options = EncodeOptions {
        ec_level: match error {
            Some(level) => parse_error_level(level)?,
            None => EcLevel::M,
        },
        version: parse_version(version)?,
        mask: parse_mask(mask)?,
        eci: parse_eci(eci)?,
        fnc1: parse_fnc1(fnc1)?,
    };
    encode_structured(text, symbols, &options)
        .map(|matrices| {
            matrices
                .into_iter()
                .map(QrCode::from_matrix)
                .collect::<Vec<_>>()
        })
        .map_err(qr_error)
}

/// Encodes an explicit list of `Segment` objects as a QR Code symbol.
///
/// No automatic mode selection takes place: each segment is encoded in its
/// own mode. The options are as for `make`. Raises `QrError` when the
/// options are invalid or a segment's content does not fit its mode.
#[pyfunction]
#[pyo3(signature = (segments, error = "m", version = None, mask = None, eci = None, fnc1 = None))]
fn make_segments(
    segments: Vec<PyRef<'_, Segment>>,
    error: &str,
    version: Option<i64>,
    mask: Option<i64>,
    eci: Option<i64>,
    fnc1: Option<&str>,
) -> PyResult<QrCode> {
    let options = EncodeOptions {
        ec_level: parse_error_level(error)?,
        version: parse_version(version)?,
        mask: parse_mask(mask)?,
        eci: parse_eci(eci)?,
        fnc1: parse_fnc1(fnc1)?,
    };
    let segments: Vec<CoreSegment> = segments
        .into_iter()
        .map(|segment| segment.segment.clone())
        .collect();
    encode_segments(&segments, &options)
        .map(QrCode::from_matrix)
        .map_err(qr_error)
}

/// Encodes an explicit list of `Segment` objects as a Micro QR Code symbol
/// (M1-M4). The options are as for `make_micro`.
#[pyfunction]
#[pyo3(signature = (segments, error = None, version = None, mask = None))]
fn make_micro_segments(
    segments: Vec<PyRef<'_, Segment>>,
    error: Option<&str>,
    version: Option<i64>,
    mask: Option<i64>,
) -> PyResult<QrCode> {
    let options = MicroOptions {
        ec_level: error.map(parse_error_level).transpose()?,
        version: parse_version(version)?,
        mask: parse_mask(mask)?,
    };
    let segments: Vec<CoreSegment> = segments
        .into_iter()
        .map(|segment| segment.segment.clone())
        .collect();
    encode_micro_segments(&segments, &options)
        .map(QrCode::from_matrix)
        .map_err(qr_error)
}

/// Encodes an explicit list of `Segment` objects as an rMQR symbol
/// (ISO/IEC 23941). The options are as for `make_rmqr`.
#[pyfunction]
#[pyo3(signature = (segments, error = None, size = None, eci = None, fnc1 = None))]
fn make_rmqr_segments(
    segments: Vec<PyRef<'_, Segment>>,
    error: Option<&str>,
    size: Option<&Bound<'_, PyAny>>,
    eci: Option<i64>,
    fnc1: Option<&str>,
) -> PyResult<QrCode> {
    let options = RmqrOptions {
        ec_level: match error {
            Some(level) => parse_error_level(level)?,
            None => EcLevel::M,
        },
        size: parse_rmqr_size(size)?,
        eci: parse_eci(eci)?,
        fnc1: parse_fnc1(fnc1)?,
    };
    let segments: Vec<CoreSegment> = segments
        .into_iter()
        .map(|segment| segment.segment.clone())
        .collect();
    encode_rmqr_segments(&segments, &options)
        .map(QrCode::from_matrix)
        .map_err(qr_error)
}

/// Python bindings for the eikomatrix-qr QR Code encoder and decoder.
#[pymodule]
fn eikomatrix_qr(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    module.add("QrError", module.py().get_type::<QrError>())?;
    module.add_class::<QrCode>()?;
    module.add_class::<Decoded>()?;
    module.add_class::<Segment>()?;
    module.add_class::<StructuredAppend>()?;
    module.add_function(wrap_pyfunction!(make, module)?)?;
    module.add_function(wrap_pyfunction!(make_micro, module)?)?;
    module.add_function(wrap_pyfunction!(make_rmqr, module)?)?;
    module.add_function(wrap_pyfunction!(make_structured, module)?)?;
    module.add_function(wrap_pyfunction!(make_segments, module)?)?;
    module.add_function(wrap_pyfunction!(make_micro_segments, module)?)?;
    module.add_function(wrap_pyfunction!(make_rmqr_segments, module)?)?;
    // maturin's generated package wrapper re-exports through `import *`,
    // which follows `__all__` — keep `__version__` in it so
    // `eikomatrix_qr.__version__` is visible. Set it last: PyO3 appends every
    // name added through `PyModule::add` to an existing list-valued `__all__`.
    module.add(
        "__all__",
        vec![
            "Decoded",
            "QrCode",
            "QrError",
            "Segment",
            "StructuredAppend",
            "make",
            "make_micro",
            "make_micro_segments",
            "make_rmqr",
            "make_rmqr_segments",
            "make_segments",
            "make_structured",
            "__version__",
        ],
    )?;
    Ok(())
}
