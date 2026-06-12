"""Smoke test for the WASIX wheel: build a 2-page PDF, render, verify pixels."""

import sys
import time


def build_pdf(page_colors):
    n = len(page_colors)
    objects = []
    page_obj_nums = [3 + 2 * i for i in range(n)]
    kids = " ".join(f"{num} 0 R" for num in page_obj_nums)
    objects.append((1, b"<< /Type /Catalog /Pages 2 0 R >>"))
    objects.append((2, f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode()))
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


def pixel(bmp, x, y):
    i = (y * bmp.width + x) * 4
    return tuple(bmp.data[i : i + 4])


t0 = time.time()
from hayro_py import PdfDocument  # noqa: E402

print(f"import ok ({time.time() - t0:.2f}s), python {sys.version.split()[0]}")

doc = PdfDocument(build_pdf([(1, 0, 0), (0, 0, 1)]))
assert doc.page_count == 2, doc.page_count
print("page_count ok:", doc.page_count)

t0 = time.time()
bmp = doc.render_page(0, scale=2.0)
assert (bmp.width, bmp.height) == (200, 100), (bmp.width, bmp.height)
assert pixel(bmp, 100, 50) == (255, 0, 0, 255), pixel(bmp, 100, 50)
assert pixel(bmp, 100, 4) == (255, 255, 255, 255), pixel(bmp, 100, 4)
print(f"render page 0 ok ({time.time() - t0:.2f}s)")

bmp2 = doc.render_page(1)
assert pixel(bmp2, 50, 25) == (0, 0, 255, 255), pixel(bmp2, 50, 25)
print("render page 1 ok")

png = bmp.to_png()
assert png[:8] == b"\x89PNG\r\n\x1a\n"
print(f"to_png ok ({len(png)} bytes)")
print("ALL OK")
