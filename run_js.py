#!/usr/bin/env python3
"""
JSPy — A JavaScript Interpreter Written in Python
===================================================
Entry point: accepts a .js file path or reads from stdin.

Usage:
    python run_js.py <file.js>
    echo 'console.log("hello")' | python run_js.py
"""

import sys

from jsinterp import interpret


def main():
    if len(sys.argv) >= 2:
        filepath = sys.argv[1]
        with open(filepath, "r", encoding="utf-8") as f:
            source = f.read()   
    else:
        source = sys.stdin.read()

    interpret(source)


if __name__ == "__main__":
    main()
