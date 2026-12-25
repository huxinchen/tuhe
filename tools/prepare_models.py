"""Fetch only a pinned release and extract the four verified ONNX weights.

The --plus option also installs the optional llama.cpp Windows runtime and
the two Qwen3-VL model files. Use --archive to work fully offline.
"""
import argparse
import hashlib
import shutil
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/huxinchen/tuhe/releases/download/v2.0.0/"
ARCHIVES = {
    False: ("Tuhe-2.0.0-Windows-x64.zip", "b1f3281e733ea55e689fa5ba11678c63755edc24d8dfedb42ffc05822e2afc48"),
    True: ("Tuhe-2.0.0-Windows-x64-Plus.zip", "c26452b4e896c9236986cca73b44947389ddc62dd4f96b7daf4294ec354d1a0d"),
}
MODELS = {
    "vision_model_quantized.onnx": "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    "dinov2s.onnx": "3afdc8bc63b50558d6e5770f5b799bb82455c2311183a2de43803f343a29d917",
    "ch_PP-OCRv4_det_infer.onnx": "d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9",
    "ch_PP-OCRv4_rec_infer.onnx": "48fc40f24f6d2a207a2b1091d3437eb3cc3eb6b676dc3ef9c37384005483683b",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def install(archive, plus):
    digest = sha(archive)
    if digest not in {v[1] for v in ARCHIVES.values()}:
        raise SystemExit("Unknown file or checksum mismatch. Use the v2.0.0 release ZIP.")
    if plus and digest != ARCHIVES[True][1]:
        raise SystemExit("--plus requires the Plus archive.")
    with ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=ROOT / ".work") as tmp:
        stage = Path(tmp)
        wanted = {"图核/_internal/models/" + n: Path("models", n) for n in MODELS}
        if plus:
            for item in z.infolist():
                path = PurePosixPath(item.filename)
                if path.parts[:2] == ("图核", "vision-plus") and not item.is_dir():
                    wanted[item.filename] = Path(*path.parts[1:])
        for src, dest in wanted.items():
            if not (ROOT / dest).resolve().is_relative_to(ROOT):
                raise SystemExit("Unexpected destination")
            target = stage / dest
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(src) as fp, target.open("wb") as out:
                shutil.copyfileobj(fp, out, 1024 * 1024)
            if dest.name in MODELS and sha(target) != MODELS[dest.name]:
                raise SystemExit("Model checksum mismatch: " + dest.name)
        for dest in wanted.values():
            (ROOT / dest).parent.mkdir(parents=True, exist_ok=True)
            (stage / dest).replace(ROOT / dest)
    print("Verified and installed", len(wanted), "files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="v2.0.0 ZIP to use instead of a download")
    parser.add_argument("--plus", action="store_true", help="also install the optional Windows runtime and Qwen3-VL")
    args = parser.parse_args()
    cache = ROOT / ".work"
    cache.mkdir(exist_ok=True)
    if args.archive:
        install(args.archive, args.plus)
        return
    if not args.plus and all((ROOT / "models" / n).is_file() and sha(ROOT / "models" / n) == v for n, v in MODELS.items()):
        print("Model checksums verified. No download required.")
        return
    name, _ = ARCHIVES[args.plus]
    print("Downloading", URL + name, flush=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        dest = Path(temp) / name
        with urllib.request.urlopen(URL + name, timeout=120) as response, dest.open("wb") as out:
            shutil.copyfileobj(response, out, 1024 * 1024)
        install(dest, args.plus)


if __name__ == "__main__":
    main()
