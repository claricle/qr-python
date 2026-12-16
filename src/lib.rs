//! Python bindings for the `qr-core` QR Code (ISO/IEC 18004) encoder.
//!
//! The extension module is a thin PyO3 shell over `qr-core`: every
//! behavior (mode selection, error correction, mask selection, matrix
//! construction, SVG and PNG projections) comes from the Rust core; this
//! crate only converts between Python objects and the core's data model.
//!
//! ```python
//! import claricle_qr
//!
//! qr = claricle_qr.make("HELLO WORLD")
//! qr.version, qr.width, qr.mask, qr.error_level  # 1, 21, 0, "M"
//! svg = qr.svg()                                  # SVG document string
//! png = qr.png()                                  # PNG bytes
//! ```

use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList};

use qr_core::{
    encode_micro_with, encode_with, to_png, to_svg, EcLevel, EncodeOptions, Error, MicroOptions,
    ModuleShape, PngOptions, QrMatrix, SvgOptions, SymbolKind,
};

create_exception!(
    claricle_qr,
    QrError,
    PyValueError,
    "An error from the qr-core encoder or projection. Subclasses ValueError."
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

/// A QR Code symbol: the module grid plus its symbol metadata.
///
/// Obtained from `claricle_qr.make(...)` or `claricle_qr.make_micro(...)`;
/// instances are immutable and not constructed directly.
#[pyclass(name = "QrCode", module = "claricle_qr", frozen)]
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

/// Encodes `text` as a QR Code symbol.
///
/// `error` is the error-correction level: "L", "M", "Q" or "H"
/// (case-insensitive; default "M"). `version` fixes the symbol version 1-40
/// (default: the smallest version that fits). `mask` fixes the data mask
/// 0-7 (default: the lowest-penalty mask). `eci` adds an ECI assignment
/// number.
///
/// Raises `QrError` (a subclass of `ValueError`) when the options or the
/// input are invalid.
#[pyfunction]
#[pyo3(signature = (text, error = "m", version = None, mask = None, eci = None))]
fn make(
    text: &str,
    error: &str,
    version: Option<i64>,
    mask: Option<i64>,
    eci: Option<i64>,
) -> PyResult<QrCode> {
    let options = EncodeOptions {
        ec_level: parse_error_level(error)?,
        version: parse_version(version)?,
        mask: parse_mask(mask)?,
        eci: parse_eci(eci)?,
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

/// Python bindings for the qr-core QR Code encoder.
#[pymodule]
fn claricle_qr(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    module.add("QrError", module.py().get_type::<QrError>())?;
    module.add_class::<QrCode>()?;
    module.add_function(wrap_pyfunction!(make, module)?)?;
    module.add_function(wrap_pyfunction!(make_micro, module)?)?;
    // maturin's generated package wrapper re-exports through `import *`,
    // which follows `__all__` — keep `__version__` in it so
    // `claricle_qr.__version__` is visible. Set it last: PyO3 appends every
    // name added through `PyModule::add` to an existing list-valued `__all__`.
    module.add(
        "__all__",
        vec!["QrCode", "QrError", "make", "make_micro", "__version__"],
    )?;
    Ok(())
}
