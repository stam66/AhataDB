"""Small original fixtures and strict format probes; no external media/tools required."""

import io
import re
import struct
import wave
import xml.etree.ElementTree as ET
from importlib.metadata import PackageNotFoundError, version


def pillow():
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise ValueError(
            "Media generation requires the optional media dependencies: install ahatadb[media]"
        ) from exc
    return Image, ImageDraw


def processor_identity():
    try:
        installed = version("Pillow")
    except PackageNotFoundError as exc:
        raise ValueError("install ahatadb[media] to generate original media") from exc
    from PIL import features

    return {
        "pillow": installed,
        "zlib": features.version_codec("zlib"),
        "jpeg": features.version_codec("jpg"),
        "jpeg_turbo": features.version_feature("libjpeg_turbo") or "none",
    }


def pattern(seed: str, width=256, height=192, frame=0):
    Image, ImageDraw = pillow()
    colors = [tuple(bytes.fromhex(seed)[i : i + 3]) for i in (0, 3, 6)]
    image = Image.new("RGB", (width, height), colors[0])
    draw = ImageDraw.Draw(image)
    for i in range(8):
        x = (int(seed[i * 2 : i * 2 + 2], 16) + frame * 11 + i * 29) % width
        y = (int(seed[32 + i * 2 : 34 + i * 2], 16) + i * 17) % height
        radius = max(3, min(width, height) // (4 + i))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=colors[1 + i % 2])
    draw.line((0, height // 2, width - 1, height // 2), fill=(245, 245, 245), width=2)
    return image


def image_bytes(image, format_name, **options):
    output = io.BytesIO()
    image.save(output, format=format_name, **options)
    return output.getvalue()


def raster(seed):
    Image, _ = pillow()
    original = pattern(seed)
    return (
        (
            image_bytes(original, "PNG", compress_level=9, optimize=False),
            "png",
            "image/png",
            {"width_px": 256, "height_px": 192},
            {"operation": "procedural_pattern", "version": 1},
        ),
        (
            image_bytes(
                original.resize((128, 96), Image.Resampling.LANCZOS),
                "JPEG",
                quality=80,
                subsampling=0,
                optimize=False,
                progressive=False,
            ),
            "jpg",
            "image/jpeg",
            {"width_px": 128, "height_px": 96},
            {"operation": "resize", "resampling": "lanczos", "quality": 80, "subsampling": 0},
        ),
        (
            image_bytes(
                original.resize((64, 48), Image.Resampling.LANCZOS),
                "PNG",
                compress_level=9,
                optimize=False,
            ),
            "png",
            "image/png",
            {"width_px": 64, "height_px": 48},
            {"operation": "resize", "resampling": "lanczos"},
        ),
    )


AVATAR_BACKGROUNDS = (
    (38, 70, 83),
    (42, 157, 143),
    (233, 196, 106),
    (244, 162, 97),
    (231, 111, 81),
    (69, 123, 157),
    (106, 76, 147),
    (129, 178, 154),
    (188, 108, 37),
    (96, 108, 56),
    (157, 78, 221),
    (0, 119, 182),
)
AVATAR_FOREGROUNDS = ((250, 250, 245), (29, 53, 87), (255, 236, 209), (20, 33, 61))


def _avatar_colours(seed):
    data = bytes.fromhex(seed)
    background = AVATAR_BACKGROUNDS[data[0] % len(AVATAR_BACKGROUNDS)]
    choices = [c for c in AVATAR_FOREGROUNDS if abs(sum(c) - sum(background)) > 150]
    return data, background, choices[data[1] % len(choices)]


def _avatar_representations(image, operation):
    Image, _ = pillow()
    return (
        (
            image_bytes(image, "PNG", compress_level=9, optimize=False),
            "png",
            "image/png",
            {"width_px": 128, "height_px": 128},
            {"operation": operation, "version": 1},
        ),
        (
            image_bytes(
                image.resize((48, 48), Image.Resampling.LANCZOS),
                "PNG",
                compress_level=9,
                optimize=False,
            ),
            "png",
            "image/png",
            {"width_px": 48, "height_px": 48},
            {"operation": "resize", "resampling": "lanczos"},
        ),
    )


def person_avatar(seed):
    """Abstract head-and-shoulders figure; depicts nobody."""
    Image, ImageDraw = pillow()
    data, background, figure = _avatar_colours(seed)
    image = Image.new("RGB", (128, 128), background)
    draw = ImageDraw.Draw(image)
    head = 22 + data[2] % 5
    draw.ellipse((64 - head, 50 - head, 64 + head, 50 + head), fill=figure)
    width = 44 + data[3] % 9
    draw.ellipse((64 - width, 84, 64 + width, 180), fill=figure)
    accent = data[4] % 4
    if accent == 1:
        draw.rectangle((0, 0, 127, 127), outline=figure, width=5)
    elif accent == 2:
        draw.ellipse((98, 10, 118, 30), fill=figure)
    elif accent == 3:
        draw.rectangle((0, 0, 127, 9), fill=figure)
    return _avatar_representations(image, "person_avatar")


def organisation_emblem(seed):
    """Symmetric block emblem for an organisation."""
    Image, ImageDraw = pillow()
    data, background, mark = _avatar_colours(seed)
    image = Image.new("RGB", (128, 128), background)
    draw = ImageDraw.Draw(image)
    bits = int.from_bytes(data[2:4], "big") | 0b100
    for row in range(5):
        for column in range(3):
            if bits >> (row * 3 + column) & 1:
                for x in {column, 4 - column}:
                    left, top = 24 + x * 16, 24 + row * 16
                    draw.rectangle((left, top, left + 15, top + 15), fill=mark)
    return _avatar_representations(image, "organisation_emblem")


def svg(seed):
    colors = ["#" + seed[i : i + 6] for i in (0, 6, 12)]
    data = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="192" viewBox="0 0 256 192">'
        f"<title>Original Ahata geometric illustration {seed[:8]}</title>"
        f'<rect width="256" height="192" fill="{colors[0]}"/>'
        f'<circle cx="90" cy="96" r="60" fill="{colors[1]}"/>'
        f'<path d="M128 24 L232 168 L64 168 Z" fill="{colors[2]}"/></svg>'
    )
    return (
        data.encode(),
        "svg",
        "image/svg+xml",
        {"width_px": 256, "height_px": 192},
        {"operation": "geometric_svg", "version": 1},
    )


def wav(seed):
    sample_rate, frequency, amplitude = 8000, 220 + int(seed[:4], 16) % 440, 3000
    samples = []
    for sample in range(sample_rate):
        phase = (sample * frequency) % sample_rate
        value = amplitude - abs(phase * 4 * amplitude // sample_rate - 2 * amplitude)
        samples.append(struct.pack("<h", value))
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(b"".join(samples))
    return (
        output.getvalue(),
        "wav",
        "audio/wav",
        {"duration_ms": 1000},
        {
            "operation": "triangle_tone",
            "sample_rate": sample_rate,
            "channels": 1,
            "sample_width": 2,
            "frequency_hz": frequency,
            "amplitude": amplitude,
            "version": 1,
        },
    )


def _chunk(name, payload):
    return name + struct.pack("<I", len(payload)) + payload + (b"\0" if len(payload) % 2 else b"")


def avi(seed):
    Image, _ = pillow()
    width, height, frames, fps = 64, 48, 4, 4
    frame_size = width * height * 3
    main = struct.pack(
        "<14I",
        1_000_000 // fps,
        frame_size * fps,
        0,
        16,
        frames,
        0,
        1,
        frame_size,
        width,
        height,
        0,
        0,
        0,
        0,
    )
    stream = struct.pack(
        "<4s4sIHH8I4h",
        b"vids",
        b"DIB ",
        0,
        0,
        0,
        0,
        1,
        fps,
        0,
        frames,
        frame_size,
        0xFFFFFFFF,
        0,
        0,
        0,
        width,
        height,
    )
    bitmap = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, frame_size, 0, 0, 0, 0)
    hdrl = _chunk(
        b"LIST",
        b"hdrl"
        + _chunk(b"avih", main)
        + _chunk(b"LIST", b"strl" + _chunk(b"strh", stream) + _chunk(b"strf", bitmap)),
    )
    movie, index, offset = [], [], 4
    for number in range(frames):
        data = (
            pattern(seed, width, height, number)
            .transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            .tobytes("raw", "BGR")
        )
        packed = _chunk(b"00db", data)
        movie.append(packed)
        index.append(struct.pack("<4sIII", b"00db", 16, offset, len(data)))
        offset += len(packed)
    data = _chunk(
        b"RIFF",
        b"AVI "
        + hdrl
        + _chunk(b"LIST", b"movi" + b"".join(movie))
        + _chunk(b"idx1", b"".join(index)),
    )
    return (
        data,
        "avi",
        "video/x-msvideo",
        {"width_px": width, "height_px": height, "duration_ms": 1000},
        {
            "operation": "rgb_animation",
            "frames": frames,
            "fps": fps,
            "codec": "rawvideo",
            "version": 1,
        },
    )


def pdf(asset_id, generated_on):
    lines = [
        f"Ahata Group - synthetic document {asset_id:05d}",
        "Original software fixture",
        f"Simulated date: {generated_on}",
        "No real personal or clinical records.",
    ]
    content = b"BT /F1 14 Tf 50 780 Td\n"
    for i, text in enumerate(lines):
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content += ("0 -22 Td\n" if i else "").encode() + f"({escaped}) Tj\n".encode()
    content += b"ET\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        (
            f"<< /Title (Ahata synthetic document {asset_id}) /Author (Stamatis Kapetanakis) >>"
        ).encode(),
    ]
    data, offsets = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    data += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 6 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return (
        data,
        "pdf",
        "application/pdf",
        {"page_count": 1},
        {"operation": "synthetic_pdf", "version": 1},
    )


def _riff_chunks(data, start, end):
    offset = start
    while offset < end:
        if offset + 8 > end:
            raise ValueError("truncated RIFF chunk")
        name, size = data[offset : offset + 4], struct.unpack_from("<I", data, offset + 4)[0]
        stop = offset + 8 + size
        if stop > end:
            raise ValueError("RIFF chunk exceeds container")
        yield name, data[offset + 8 : stop]
        offset = stop + size % 2
    if offset != end:
        raise ValueError("RIFF padding mismatch")


def _probe(data: bytes, mime_type: str) -> dict:
    """Validate our bounded fixture formats and return their physical metadata."""
    if mime_type in {"image/png", "image/jpeg"}:
        Image, _ = pillow()
        image_format = {"image/png": "PNG", "image/jpeg": "JPEG"}[mime_type]
        with Image.open(io.BytesIO(data), formats=[image_format]) as image:
            if image.format != {"image/png": "PNG", "image/jpeg": "JPEG"}[mime_type]:
                raise ValueError("image MIME mismatch")
            dimensions = {"width_px": image.width, "height_px": image.height}
            if not 1 <= image.width <= 4096 or not 1 <= image.height <= 4096:
                raise ValueError("image dimensions outside fixture bounds")
            image.verify()
        with Image.open(io.BytesIO(data), formats=[image_format]) as image:
            image.load()
        return dimensions
    if mime_type == "image/svg+xml":
        if b"<!" in data or b"href" in data or b"script" in data or b"url(" in data:
            raise ValueError("SVG fixture contains active or external content")
        root = ET.fromstring(data)
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError("SVG root missing")
        allowed = {
            "svg": {"width", "height", "viewBox"},
            "title": set(),
            "rect": {"width", "height", "x", "y", "fill"},
            "circle": {"cx", "cy", "r", "fill"},
            "path": {"d", "fill"},
        }
        for element in root.iter():
            name = element.tag.removeprefix("{http://www.w3.org/2000/svg}")
            if name not in allowed or set(element.attrib) - allowed[name]:
                raise ValueError("SVG fixture contains active or unsupported elements/attributes")
            if (
                "fill" in element.attrib
                and re.fullmatch(r"#[0-9a-fA-F]{6}", element.attrib["fill"]) is None
            ):
                raise ValueError("SVG fixture fill must be a literal RGB colour")
        return {"width_px": int(root.attrib["width"]), "height_px": int(root.attrib["height"])}
    if mime_type == "audio/wav":
        with wave.open(io.BytesIO(data), "rb") as audio:
            if (
                audio.getnchannels() != 1
                or audio.getsampwidth() != 2
                or audio.getcomptype() != "NONE"
            ):
                raise ValueError("unsupported WAV fixture format")
            frames = audio.getnframes()
            if len(audio.readframes(frames)) != frames * 2:
                raise ValueError("truncated WAV samples")
            return {"duration_ms": frames * 1000 // audio.getframerate()}
    if mime_type == "video/x-msvideo":
        if (
            data[:4] != b"RIFF"
            or data[8:12] != b"AVI "
            or struct.unpack_from("<I", data, 4)[0] != len(data) - 8
        ):
            raise ValueError("invalid AVI container")
        main, bitmap, stream, frames = None, None, None, []
        for name, payload in _riff_chunks(data, 12, len(data)):
            if name == b"LIST" and payload[:4] == b"hdrl":
                for child, value in _riff_chunks(payload, 4, len(payload)):
                    if child == b"avih":
                        main = struct.unpack("<14I", value)
                    if child == b"LIST" and value[:4] == b"strl":
                        for sub, body in _riff_chunks(value, 4, len(value)):
                            if sub == b"strf":
                                bitmap = struct.unpack("<IiiHHIIiiII", body)
                            if sub == b"strh":
                                stream = struct.unpack("<4s4sIHH8I4h", body)
            if name == b"LIST" and payload[:4] == b"movi":
                frames = [
                    value
                    for child, value in _riff_chunks(payload, 4, len(payload))
                    if child == b"00db"
                ]
        if not main or not bitmap or not stream or main[4] != len(frames) or not frames:
            raise ValueError("AVI frame/header mismatch")
        width, height = main[8:10]
        if bitmap[1:6] != (width, height, 1, 24, 0) or stream[0] != b"vids" or not main[0]:
            raise ValueError("invalid raw AVI stream")
        if any(len(frame) != ((width * 3 + 3) // 4 * 4) * height for frame in frames):
            raise ValueError("truncated AVI frame")
        return {
            "width_px": width,
            "height_px": height,
            "duration_ms": len(frames) * main[0] // 1000,
        }
    if mime_type == "application/pdf":
        if not data.startswith(b"%PDF-1.4") or not data.endswith(b"%%EOF\n"):
            raise ValueError("invalid PDF envelope")
        match = re.search(rb"startxref\n(\d+)\n%%EOF", data)
        if not match or data[int(match.group(1)) :][:5] != b"xref\n":
            raise ValueError("PDF cross-reference offset mismatch")
        if any(token in data for token in (b"/JavaScript", b"/Launch", b"/URI", b"/EmbeddedFile")):
            raise ValueError("active PDF content is not allowed")
        return {"page_count": len(re.findall(rb"/Type /Page\s", data))}
    raise ValueError(f"unsupported synthetic MIME type: {mime_type}")


def probe(data: bytes, mime_type: str) -> dict:
    try:
        return _probe(data, mime_type)
    except (
        struct.error,
        wave.Error,
        ET.ParseError,
        IndexError,
        KeyError,
        ZeroDivisionError,
    ) as exc:
        raise ValueError(f"invalid {mime_type} fixture: {exc}") from exc
