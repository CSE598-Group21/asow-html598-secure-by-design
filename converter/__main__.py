"""Converter command line (Q44, Q55):

    python -m converter IN -o OUT [--source-url URL] [--bundle-root DIR]
                                  [--parser auto|html5lib|stdlib]
                                  [--encoding LABEL] [--report PATH]

Q44 changed: collisions between input, output, and report paths are
rejected before writing; exit 0 once the validated page and report are
written (including fallback pages); read/write errors exit 1 (§13
"operational failures"); configuration errors exit 2.
"""
import argparse
import json
import os
import sys

from html598 import limits

from . import ConversionError, convert_document

EXIT_IO = 1
EXIT_USAGE = 2


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m converter")
    ap.add_argument("input", help="HTML 5.1 file")
    ap.add_argument("-o", "--output", required=True, help=".h598 output path")
    ap.add_argument("--source-url", help="original URL, for resolving relative references")
    ap.add_argument("--bundle-root", help="bundle directory (default: the output's folder)")
    ap.add_argument("--parser", choices=("auto", "html5lib", "stdlib"), default="auto")
    ap.add_argument("--encoding", help="override the detected encoding (a BOM still wins)")
    ap.add_argument("--report", help="report path (default: OUTPUT.report.json)")
    args = ap.parse_args(argv)
    report_path = args.report or args.output + ".report.json"
    paths = {"input": args.input, "output": args.output, "report": report_path}
    real = {k: os.path.realpath(v) for k, v in paths.items()}

    def same_file(a, b):
        if real[a] == real[b]:
            return True
        try:                                       # R9-18: hard links are the same file
            return os.path.samefile(paths[a], paths[b])
        except OSError:                            # a path that does not exist yet
            return False
    for a, b in (("input", "output"), ("input", "report"), ("output", "report")):
        if same_file(a, b):
            print(f"converter: path collision: {a} and {b} are the same file ({paths[a]})",
                  file=sys.stderr)
            return EXIT_USAGE
    try:
        with open(args.input, "rb") as f:
            data = f.read(limits.LEGACY_SOURCE_BYTES + 1)      # §10 / Q46: bounded read
    except OSError as e:
        print(f"converter: cannot read {args.input}: {e.strerror}", file=sys.stderr)
        return EXIT_IO
    try:
        result = convert_document(data, parser=args.parser, encoding=args.encoding,
                                  source_url=args.source_url, input_path=args.input,
                                  output_path=args.output, bundle_root=args.bundle_root)
    except ConversionError as e:
        print(f"converter: {e}", file=sys.stderr)
        return EXIT_USAGE
    report = result.report
    if len(data) > limits.LEGACY_SOURCE_BYTES:
        print(f"converter: input exceeds {limits.LEGACY_SOURCE_BYTES} bytes; converted the first "
              f"{limits.LEGACY_SOURCE_BYTES} bytes", file=sys.stderr)
    try:
        with open(args.output, "wb") as f:
            f.write(result.output)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1, ensure_ascii=False)
            f.write("\n")
    except OSError as e:
        print(f"converter: cannot write: {e.strerror}", file=sys.stderr)
        return EXIT_IO
    enc = report["encoding"]
    print(f"converter: converted {args.input} -> {args.output} ({report['parser']}, "
          f"{enc['name']} from {enc['source']}, fallback {report['fallback']}, "
          f"{len(report['changes'])} changes); report: {report_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):          # same bytes on every OS
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
