# hayro-py

Python bindings for [hayro](https://github.com/LaurenzV/hayro), a pure-Rust PDF
rasterizer. Renders PDF pages to RGBA bitmaps. Because hayro has no C
dependencies, this package builds for native targets (macOS arm64, Linux
x86_64, ...) and for WASIX (`wasm32-wasmer-wasi-dl`) alike.

## Usage

```python
from hayro_py import PdfDocument

doc = PdfDocument.open("file.pdf")          # or PdfDocument(pdf_bytes)
print(doc.page_count)

bmp = doc.render_page(0, scale=2.0)         # 0-based index; 1.0 = 72 dpi
bmp.width, bmp.height                       # pixel dimensions
bmp.data                                    # raw RGBA bytes (straight alpha)
bmp.to_png()                                # PNG-encoded bytes

# Interop with Pillow (available on WASIX via pythonindex.wasix.org):
from PIL import Image
img = Image.frombytes("RGBA", (bmp.width, bmp.height), bmp.data)
```

## Building

Native (any platform with Rust + Python >= 3.9):

```sh
pip install maturin
maturin develop --release   # or: maturin build --release
pytest tests/
```

WASIX (mirrors the pydantic-core build architecture; expects the
`cpython-install` WASIX CPython and `python-wasix-binaries` checkouts as
sibling directories, plus the `wasix` rustup toolchain, wasixcc and wasm-opt):

```sh
./wasix-env.sh     # once: set up the crossenv with the patched maturin
./wasix-build.sh   # builds dist/hayro_py-*.whl with the wasm-opt-processed .so
```

The `getrandom`/`target-lexicon` pins and `[patch.crates-io]` entries in
`Cargo.toml` point at the wasix-org forks; they are required for the WASIX
target and harmless for native builds.
