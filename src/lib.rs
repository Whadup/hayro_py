use std::path::PathBuf;

use pyo3::exceptions::{PyIOError, PyIndexError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyBytes;

use hayro::hayro_interpret::InterpreterSettings;
use hayro::hayro_syntax::Pdf;
use hayro::vello_cpu::color::palette::css::{TRANSPARENT, WHITE};
use hayro::{render, RenderCache, RenderSettings};

/// A rendered page bitmap: RGBA8 pixels with straight (non-premultiplied) alpha,
/// row-major, `width * height * 4` bytes.
#[pyclass(frozen)]
struct Bitmap {
    #[pyo3(get)]
    width: u32,
    #[pyo3(get)]
    height: u32,
    data: Vec<u8>,
}

#[pymethods]
impl Bitmap {
    /// Raw RGBA pixel data. Suitable for e.g.
    /// `PIL.Image.frombytes("RGBA", (bmp.width, bmp.height), bmp.data)`.
    #[getter]
    fn data<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.data)
    }

    /// Encode the bitmap as PNG and return the encoded bytes.
    fn to_png<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        let mut out = Vec::new();
        let mut encoder = png::Encoder::new(&mut out, self.width, self.height);
        encoder.set_color(png::ColorType::Rgba);
        encoder.set_depth(png::BitDepth::Eight);
        let mut writer = encoder
            .write_header()
            .map_err(|e| PyValueError::new_err(format!("PNG encoding failed: {e}")))?;
        writer
            .write_image_data(&self.data)
            .map_err(|e| PyValueError::new_err(format!("PNG encoding failed: {e}")))?;
        writer
            .finish()
            .map_err(|e| PyValueError::new_err(format!("PNG encoding failed: {e}")))?;
        Ok(PyBytes::new(py, &out))
    }

    fn __repr__(&self) -> String {
        format!("<Bitmap {}x{} RGBA>", self.width, self.height)
    }
}

/// A loaded PDF document.
#[pyclass(frozen)]
struct PdfDocument {
    pdf: Pdf,
}

#[pymethods]
impl PdfDocument {
    /// Load a PDF document from its raw bytes.
    #[new]
    fn new(data: Vec<u8>) -> PyResult<Self> {
        let pdf = Pdf::new(data)
            .map_err(|e| PyValueError::new_err(format!("failed to parse PDF: {e:?}")))?;
        Ok(Self { pdf })
    }

    /// Load a PDF document from a file path.
    #[staticmethod]
    fn open(path: PathBuf) -> PyResult<Self> {
        let data = std::fs::read(&path)
            .map_err(|e| PyIOError::new_err(format!("{}: {e}", path.display())))?;
        Self::new(data)
    }

    /// Number of pages in the document.
    #[getter]
    fn page_count(&self) -> usize {
        self.pdf.pages().len()
    }

    /// Render page `index` (0-based) to an RGBA bitmap.
    ///
    /// `scale` multiplies the page's natural size (1.0 = 72 dpi); the background
    /// is white unless `transparent_background` is set.
    #[pyo3(signature = (index, scale=1.0, transparent_background=false))]
    fn render_page(&self, index: usize, scale: f32, transparent_background: bool) -> PyResult<Bitmap> {
        if !(scale > 0.0 && scale.is_finite()) {
            return Err(PyValueError::new_err("scale must be a positive number"));
        }
        let pages = self.pdf.pages();
        let page = pages.get(index).ok_or_else(|| {
            PyIndexError::new_err(format!(
                "page index {index} out of range (page count {})",
                pages.len()
            ))
        })?;

        let cache = RenderCache::new();
        let settings = RenderSettings {
            x_scale: scale,
            y_scale: scale,
            width: None,
            height: None,
            bg_color: if transparent_background { TRANSPARENT } else { WHITE },
        };
        let pixmap = render(page, &cache, &InterpreterSettings::default(), &settings);

        let (width, height) = (pixmap.width() as u32, pixmap.height() as u32);
        let data = pixmap
            .take_unpremultiplied()
            .into_iter()
            .flat_map(|px| [px.r, px.g, px.b, px.a])
            .collect();
        Ok(Bitmap { width, height, data })
    }

    fn __len__(&self) -> usize {
        self.page_count()
    }

    fn __repr__(&self) -> String {
        format!("<PdfDocument with {} page(s)>", self.page_count())
    }
}

#[pymodule]
fn _hayro_py(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PdfDocument>()?;
    m.add_class::<Bitmap>()?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
