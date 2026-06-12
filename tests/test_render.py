import zlib

import pytest

from hayro_py import Bitmap, PdfDocument


def _build_pdf(page_colors):
    """Build a minimal valid PDF, one page per fill color (r, g, b in 0..1).

    Each page is 100x50 pt with a 80x30 colored rectangle at (10, 10).
    """
    n = len(page_colors)
    objects = []  # list of (obj_num, body_bytes)

    page_obj_nums = [3 + 2 * i for i in range(n)]
    kids = " ".join(f"{num} 0 R" for num in page_obj_nums)

    objects.append((1, b"<< /Type /Catalog /Pages 2 0 R >>"))
    objects.append(
        (2, f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode())
    )
    for i, (r, g, b) in enumerate(page_colors):
        page_num = page_obj_nums[i]
        content_num = page_num + 1
        objects.append((
            page_num,
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 50] "
                f"/Contents {content_num} 0 R >>"
            ).encode(),
        ))
        stream = f"{r} {g} {b} rg 10 10 80 30 re f".encode()
        objects.append((
            content_num,
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        ))

    out = bytearray(b"%PDF-1.7\n")
    offsets = {}
    for num, body in sorted(objects):
        offsets[num] = len(out)
        out += b"%d 0 obj\n" % num + body + b"\nendobj\n"

    xref_pos = len(out)
    count = len(objects) + 1
    out += b"xref\n0 %d\n" % count
    out += b"0000000000 65535 f \n"
    for num in sorted(offsets):
        out += b"%010d 00000 n \n" % offsets[num]
    out += (
        b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
        % (count, xref_pos)
    )
    return bytes(out)


RED_BLUE_PDF = _build_pdf([(1, 0, 0), (0, 0, 1)])


def _pixel(bmp, x, y):
    i = (y * bmp.width + x) * 4
    return tuple(bmp.data[i : i + 4])


@pytest.fixture
def doc():
    return PdfDocument(RED_BLUE_PDF)


def test_page_count(doc):
    assert doc.page_count == 2
    assert len(doc) == 2


def test_open_from_path(tmp_path):
    path = tmp_path / "test.pdf"
    path.write_bytes(RED_BLUE_PDF)
    doc = PdfDocument.open(str(path))
    assert doc.page_count == 2


def test_invalid_pdf_raises():
    with pytest.raises(ValueError):
        PdfDocument(b"this is not a pdf")


def test_page_index_out_of_range(doc):
    with pytest.raises(IndexError):
        doc.render_page(2)


def test_render_dimensions_and_data(doc):
    bmp = doc.render_page(0)
    assert isinstance(bmp, Bitmap)
    assert (bmp.width, bmp.height) == (100, 50)
    assert len(bmp.data) == 100 * 50 * 4


def test_render_scale(doc):
    bmp = doc.render_page(0, scale=2.0)
    assert (bmp.width, bmp.height) == (200, 100)
    with pytest.raises(ValueError):
        doc.render_page(0, scale=0)


def test_render_content(doc):
    # PDF y-axis points up: the rect [10..90] x [10..40] maps to
    # bitmap rows [10..40) from the bottom.
    red = doc.render_page(0)
    assert _pixel(red, 50, 25) == (255, 0, 0, 255)  # rect center
    assert _pixel(red, 50, 2) == (255, 255, 255, 255)  # white background
    blue = doc.render_page(1)
    assert _pixel(blue, 50, 25) == (0, 0, 255, 255)


def test_transparent_background(doc):
    bmp = doc.render_page(0, transparent_background=True)
    assert _pixel(bmp, 50, 2)[3] == 0


def test_to_png(doc):
    png_bytes = doc.render_page(0).to_png()
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    # PNG must decode back to the same dimensions
    pil = pytest.importorskip("PIL.Image")
    import io

    img = pil.open(io.BytesIO(png_bytes))
    assert img.size == (100, 50)


def test_pillow_roundtrip(doc):
    pil = pytest.importorskip("PIL.Image")
    bmp = doc.render_page(0)
    img = pil.frombytes("RGBA", (bmp.width, bmp.height), bmp.data)
    assert img.getpixel((50, 25)) == (255, 0, 0, 255)
