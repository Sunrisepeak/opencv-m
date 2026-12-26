#!/usr/bin/env python3
"""snapshot.py <gen/name> [<cmake argument>...] -- the frozen configuration of the machine this runs on.

A directory of gen/ is what CMake generates for a system: gen/<os>, or gen/<os>-<arch> where an architecture
of the system has one of its own (build.mcpp takes the latter first). This configures the pinned OpenCV with
the options every snapshot has, and writes the files gen/common does not hold in the same words, with the
paths of this machine taken out. commands.txt beside it, which is not kept, has the words each unit is
compiled with: mcpp.toml states them.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
OFF = """OPENCL IPP ITT OPENMP EIGEN LAPACK TIFF WEBP OPENEXR OPENJPEG JASPER AVIF JPEGXL GTK QT GSTREAMER FFMPEG
UNIFONT KLEIDICV CAROTENE NDSRVP GDAL GDCM VTK OBSENSOR 1394 ADE VA VA_INTEL IMGCODEC_GIF SPNG FASTCV ONNXRUNTIME""".split()
OPTIONS = ["-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DBUILD_SHARED_LIBS=OFF",
           "-DBUILD_LIST=core,imgproc,imgcodecs,highgui,videoio,dnn", "-DBUILD_ZLIB=ON", "-DBUILD_PNG=ON", "-DBUILD_JPEG=ON",
           "-DBUILD_TESTS=OFF", "-DBUILD_PERF_TESTS=OFF", "-DBUILD_EXAMPLES=OFF", "-DBUILD_opencv_apps=OFF",
           "-DBUILD_JAVA=OFF", "-DBUILD_opencv_python3=OFF", *(f"-DWITH_{word}=OFF" for word in OFF)]
# What a snapshot does not keep: tests, OpenCL and the fonts, which gen/common/synth has; and which modules are
# built, where the feature `dnn' has its say.
LEFT = re.compile(r"/test/|opencl_kernels|builtin_font|^opencv2/opencv_modules\.hpp$|^CMakeFiles/|\.(sve|sve2|lasx|rvv|vsx3|sse2|ssse3)\.cpp$")


def neutral(text, build, source):
    """The text without this machine: OpenCV's sources by their place in the tree, its build directory by name."""
    for root in (source, build):
        text = text.replace(root.as_posix() + "/", "")
    text = re.sub(r'(#define OPENCV_(?:BUILD|INSTALL)\w*DIR\w* )"[^"]*"', r'\1"<build>"', text)
    text = text.replace("Version control:               unknown", "Version control:               5.0.0")
    text = re.sub(r'(CMake build tool: +|Python \(for build\): +)\S*/(\w+)', r"\1\2", text)
    return re.sub(r'(    Host: +\w+) \S+ ', r"\1 ", text)


def configured(build, source, arguments):
    subprocess.run(["cmake", "-G", "Ninja", "-S", source, "-B", build, *OPTIONS, *arguments], check=True)
    return {p.relative_to(build).as_posix(): neutral(p.read_text(encoding="utf-8"), build, source)
            for p in sorted(build.rglob("*")) if p.suffix in (".h", ".hpp", ".inc", ".cpp") and p.is_file()}


def commands(build, source):
    rows = set()
    for unit in json.loads((build / "compile_commands.json").read_text(encoding="utf-8")):
        words = [w for w in re.split(r"\s+", unit["command"].replace("\\", "/")) if re.match(r"[-/](D|m|std|f|arch)", w)]
        rows.add(neutral(unit["file"].replace("\\", "/"), build, source) + " | " + " ".join(sorted(set(words))))
    return "\n".join(sorted(rows)) + "\n"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__.splitlines()[0])
    out, source = ROOT / sys.argv[1], ROOT / "third_party/opencv-5.0.0"
    common = ROOT / "gen/common"
    with tempfile.TemporaryDirectory() as directory:
        build = pathlib.Path(directory).resolve()
        made = configured(build, source, sys.argv[2:])
        written = [name for name, text in made.items() if not LEFT.search(name)
                   and not ((common / name).is_file() and (common / name).read_text(encoding="utf-8") == text)]
        for name in written:
            path = out / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(made[name], encoding="utf-8", newline="\n")
        (out / "commands.txt").write_text(commands(build, source), encoding="utf-8", newline="\n")
    print(f"{sys.argv[1]}: {len(written)} files of its own")


main()
