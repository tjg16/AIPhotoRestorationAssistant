"""Embed album descriptions without transcoding a JPEG."""

import argparse
import datetime as dt
import io
import os
from pathlib import Path
import re
import struct
import tempfile
from xml.sax.saxutils import escape

from PIL import Image
from . import __version__, archive

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DATE = re.compile(
    r"(?:^| - )(?:(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.? (\d{1,2}),? (\d{4})|(\d{4})-(\d\d)-(\d\d))(?= - \d+$|$)",
    re.I,
)
XMP = b"http://ns.adobe.com/xap/1.0/\0"


def describe(path):
    title = (
        re.sub(r"-(cloud|hybrid|restored)$", "", Path(path).stem, flags=re.I).strip()
        or Path(path).stem
    )
    title = re.sub(r"[\x00-\x1f]", " ", title)
    match = DATE.search(title)
    day = None
    if match:
        m, d, y, *iso = match.groups()
        try:
            day = (
                dt.date(int(y), MONTHS.index(m[:3].lower()) + 1, int(d))
                if m
                else dt.date(*map(int, iso))
            )
        except ValueError:
            pass
    subject = title.split(" - ")[0]
    tags = []
    for phrase in re.split(r" and | & |, ", subject):
        phrase = re.sub(r" +\([^)]*\)", "", phrase)
        phrase = re.sub(r"^\d+(?:st|nd|rd|th) Lt$", "", phrase)
        phrase = re.split(r" with | in |\s*\(|[’']s ", phrase)[0].strip()
        if re.search(
            r"\b(unknown|other|friend|cousin|baby|dog|male|children|photo|scan|image)\b",
            phrase,
            re.I,
        ):
            continue
        if (
            phrase
            and len(phrase.encode()) <= 64
            and all(
                w[0].isupper()
                and w.replace("-", "")
                .replace("'", "")
                .replace("’", "")
                .rstrip(".")
                .isalpha()
                for w in phrase.split()
            )
        ):
            tags.append(phrase)
            parts = phrase.split()
            if len(parts) > 1 and parts[-1] in ("Sr", "Jr", "III", "II"):
                parts.pop()
            if len(parts) > 1 and len(parts[-1]) > 2 and not parts[-1].endswith("."):
                tags.append(parts[-1])
    return title, day, list(dict.fromkeys(tags))


def segment(marker, payload):
    if len(payload) > 65533:
        raise ValueError("Metadata exceeds JPEG segment capacity")
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def iptc(title, day, tags, history):
    def field(record, key, data):
        return bytes([28, record, key]) + struct.pack(">H", len(data)) + data

    body = field(1, 90, b"\x1b%G") + field(2, 0, b"\0\4")
    if len(title.encode()) <= 64:
        body += field(2, 5, title.encode())
    for tag in tags:
        body += field(2, 25, tag.encode())
    if day:
        body += field(2, 55, day.strftime("%Y%m%d").encode())
    body += field(2, 120, title.encode())
    if len(history.encode()) <= 256:
        body += field(2, 40, history.encode())
    return segment(
        237,
        b"Photoshop 3.0\08BIM\x04\x04\0\0"
        + struct.pack(">I", len(body))
        + body
        + b"\0" * (len(body) % 2),
    )


def fields(path, history, attrs="", keywords=()):
    title, day, tags = describe(path)
    tags = list(dict.fromkeys([*tags, *keywords]))
    if any(not t.strip() or len(t.encode()) > 64 for t in tags):
        raise ValueError("Invalid keyword")
    date = ""
    ex = Image.Exif()
    if title.isascii():
        ex[270] = title
    if day:
        when = day.isoformat()
        date = f' photoshop:DateCreated="{when}" exif:DateTimeOriginal="{when}"'
        ex[34665] = {36867: day.strftime("%Y:%m:%d 12:00:00")}
        history += " Date from filename. Noon is a placeholder."
    extra = segment(225, ex.tobytes()) if ex else b""
    alt = (
        '<rdf:Alt><rdf:li xml:lang="x-default">' + escape(title) + "</rdf:li></rdf:Alt>"
    )
    words = "".join("<rdf:li>" + escape(t) + "</rdf:li>" for t in tags)
    xmp = f'''<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pr="https://github.com/tjg16/AIPhotoRestorationAssistant/ns/1/" xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/" xmlns:exif="http://ns.adobe.com/exif/1.0/" xmlns:tiff="http://ns.adobe.com/tiff/1.0/" xmp:CreatorTool="AI Photo Restoration Assistant {__version__}"{attrs}{date}><dc:title>{alt}</dc:title><dc:description>{alt}</dc:description><tiff:ImageDescription>{alt}</tiff:ImageDescription><dc:subject><rdf:Bag>{words}</rdf:Bag></dc:subject><photoshop:Instructions>{escape(history)}</photoshop:Instructions></rdf:Description></rdf:RDF></x:xmpmeta>'''.encode()
    return extra + segment(225, XMP + xmp) + iptc(title, day, tags, history)


def embed(data, block):
    # Keep JFIF first. Only add segments, preserving every byte of the scan.
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Expected JPEG")
    pos = 2
    if data[2:4] == b"\xff\xe0":
        pos = 4 + int.from_bytes(data[4:6], "big")
    if data[pos : pos + len(block)] == block:
        return data
    with Image.open(io.BytesIO(data)) as im:
        if any(k in ("APP1", "APP13") for k, v in im.applist):
            raise ValueError("Existing metadata, refusing to replace it")
    return data[:pos] + block + data[pos:]


def retrofit(path, history, *, apply=False, keywords=()):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not path.name.endswith("-cloud.jpg"):
        raise ValueError("Expected regular JPEG")
    old = path.read_bytes()
    new = embed(old, fields(path, history, keywords=keywords))
    with Image.open(io.BytesIO(new)) as im:
        archive.verify(im, im.size, im.info["dpi"][0])
    if old == new:
        return "unchanged"
    if not apply:
        return "planned"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(new)
        tmp.chmod(path.stat().st_mode & 0o777)
        if tmp.read_bytes() != new or path.is_symlink() or path.read_bytes() != old:
            raise ValueError("File changed")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return "updated"


def main(argv):
    p = argparse.ArgumentParser(prog="photo-restore album")
    p.add_argument("folder", type=Path)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--colorized", action="store_true")
    a = p.parse_args(argv)
    history = (
        "AI restored using cloud processing. "
        + ("Estimated colorization. " if a.colorized else "")
        + "Details may be reconstructed. Retain the original scan."
    )
    if a.folder.is_symlink():
        p.error("Choose the real output folder")
    files = sorted(a.folder.glob("*-cloud.jpg"))
    if not files:
        p.error("No *-cloud.jpg derivatives")
    for f in files:
        print(retrofit(f, history), *describe(f))
    if a.apply:
        for f in files:
            print(retrofit(f, history, apply=True), f.name)
