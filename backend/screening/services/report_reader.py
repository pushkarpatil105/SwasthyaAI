"""Isolated, short-lived PDF / image worker. No filesystem paths from the upload."""
import json
import re
import sys

MAX_PAGES = 5
MAX_PIXELS = 16_000_000
MAX_TEXT = 100_000


def group_lines(boxes):
    rows = []
    for box, text, confidence in sorted(boxes, key=lambda item: sum(p[1] for p in item[0])):
        y = sum(p[1] for p in box) / 4
        height = max(p[1] for p in box) - min(p[1] for p in box)
        if not rows or abs(rows[-1][0] - y) > max(3, height * .55):
            rows.append((y, []))
        rows[-1][1].append((min(p[0] for p in box), text, float(confidence)))
    for _, row in rows:
        if all(score >= 0.80 for _, _, score in row):
            yield " ".join(t for _, t, _ in sorted(row))


def read(raw):
    from PIL import Image, ImageOps
    import io
    import numpy as np

    engine = None

    def scan(image):
        nonlocal engine
        if engine is None:
            from rapidocr_onnxruntime import RapidOCR
            engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
        image.thumbnail((2000, 2000))
        boxes, _ = engine(np.asarray(image.convert("RGB"))[:, :, ::-1].copy())
        return "\n".join(group_lines(boxes or []))[:MAX_TEXT]

    if not raw.startswith(b"%PDF-"):
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                return {"error": "Use an image of at most 16 megapixels."}
            return {"pages": [[scan(ImageOps.exif_transpose(image)), "OCR"]]}

    import pypdfium2 as pdf
    pages = []
    with pdf.PdfDocument(raw) as doc:
        if len(doc) > MAX_PAGES:
            return {"error": "Choose a report with no more than five pages."}
        for page in doc:
            layer = page.get_textpage()
            if layer.count_chars() > MAX_TEXT:
                return {"error": "This PDF contains too much text."}
            text = layer.get_text_bounded()
            if re.search(r"\d[ \t]*(?:mg/|g/|%|mmol/|/u|/μ|/µ|x10|ml/)", text, re.I):
                pages.append([text, "PDF text"])
            else:
                bitmap = page.render(scale=min(3, 2000 / max(page.get_size())))
                pages.append([scan(bitmap.to_pil()), "OCR"])
                bitmap.close()
            page.close()
    return {"pages": pages}


if __name__ == "__main__":
    try:
        result = read(sys.stdin.buffer.read())
    except Exception:
        result = {"error": "Cannot read this report. Try a clear image or an unlocked PDF."}
    sys.stdout.buffer.write(json.dumps(result).encode("utf-8"))
