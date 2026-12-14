# BackEndCore

[![Tests](https://github.com/gcallah/BackEndCore/actions/workflows/main.yml/badge.svg?branch=main)](https://github.com/gcallah/BackEndCore/actions/workflows/main.yml)

Documentation: https://gcallah.github.io/BackEndCore/

## Building the site

The documentation site lives in `docs/` and is served by GitHub Pages from
`main`. Package overviews are written in `bin/build_site.py`; the module and
function listings are pulled from the code's docstrings. The theme is in
`docs-src/style.css`. After changing code or docs, run `make site` and commit `docs/`.
