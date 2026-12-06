"""PyInstaller entry point. No arguments opens the app window; arguments run the CLI."""
import sys

from shroudstock.cli import main

if __name__ == "__main__":
    sys.exit(main())
