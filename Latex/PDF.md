# Building the linked textbook

Run from the repository root with LuaLaTeX, latexmk, the book's fonts,
qpdf 11 or newer, Poppler and Python 3.10 or newer. Use a fresh build
directory when changing the preamble. Keep versioned copies under the
ignored `out/` directory. Avoid overwriting earlier editions.

~~~sh
set -e
build="$PWD/out/build-1.58.0"
mkdir -p "$build"
(
  cd Latex
  TEXINPUTS=.:./latexcad//: latexmk -e '$max_repeat=8;' -lualatex \
    -interaction=nonstopmode -halt-on-error -outdir="$build" 00_main.tex
)
python3 -B Latex/check_navigation.py "$build/00_main.pdf"
cp -n "$build/00_main.pdf" out/Structured-Computer-Architecture-v1.58.0.pdf
~~~

The compact and detailed contents both link the entry title and its page
number. Local contents at the start of a chapter link into that chapter.
The PDF viewer's outline offers a third way to navigate.

The check follows the PDF destination tree and bookmarks. For each numbered
chapter and its first numbered section it checks that the links cover the
printed words and page numbers in both global tables. It also checks the
first section in each local table. Chapter 7 has no numbered sections.
Link rectangles use PDF coordinates, with the origin at the lower left.
The program converts Poppler's top-down word positions before checking them.

Use the full PDF for this test. Extracted chapters need not contain the
other chapters, their page anchors or the two global contents tables.
