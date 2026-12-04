import sys

from tsqx.emitter import Emitter


def main():
    from argparse import ArgumentParser

    from tsqx.__about__ import __version__

    argparser = ArgumentParser(description="Generate Asymptote code.")
    argparser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    argparser.add_argument(
        "-p",
        "--pre",
        help="Adds a preamble.",
        action="store_true",
        dest="preamble",
        default=False,
    )
    argparser.add_argument(
        "fname",
        help="Read from file rather than stdin.",
        metavar="filename",
        nargs="?",
        default="",
    )
    argparser.add_argument(
        "-s",
        "--size",
        help="Set image size in preamble.",
        action="store",
        dest="size",
        default="8cm",
    )
    argparser.add_argument(
        "-b",
        "--soft-label",
        help="Don't draw dots on points by default.",
        action="store_true",
        dest="soft_label",
        default=False,
    )
    argparser.add_argument(
        "-t",
        "--terse",
        help="Hide the advertisement and orig source",
        action="store_true",
        dest="terse",
        default=False,
    )

    args = argparser.parse_args()
    stream = open(args.fname, "r") if args.fname else sys.stdin
    emitter = Emitter(stream, **vars(args))
    try:
        emitter.emit()
    except SyntaxError as e:
        sys.exit(f"tsqx: {e}")


if __name__ == "__main__":
    main()
