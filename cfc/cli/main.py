from __future__ import annotations

from cfc.cli.parser import build_parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 1

    return int(handler(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
