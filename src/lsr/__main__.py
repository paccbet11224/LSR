import sys

if __name__ == "__main__":
    if sys.argv[1:2] == ["run"]:
        from .channels.headless import main

        raise SystemExit(main(sys.argv[2:]))
    from .channels.cli import main

    main()
