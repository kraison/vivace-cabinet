"""docs/architecture/figures.py -- draws the figures in
docs/architecture.md as standalone SVG files beside this script.

Every box and arrow is placed by hand: the coordinates below are the
layout.  After a change the figure shows, edit its function, then run

    python3 docs/architecture/figures.py

and look at the result before committing it.  Python 3, standard
library only, with the shared helpers in svgfig.py (vendored from the
diagrams skill)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True  # no __pycache__ beside the figures
from svgfig import Fig, write_figures  # noqa: E402  (vendored beside us)

# Five columns, 180 wide with 30 between them.
COL = [20, 230, 440, 650, 860]
W = 180


# ================================================================ FIG 1
# The library, top to bottom: the add-on systems, the API, the two
# database types and the class they share, what each type is built
# from, and the copied structures and substrate.  HashDB's column is 1,
# TreeDB's 3 and 4; the shared class sits between them in column 2.
def fig_layers():
    f = Fig("ly", 1060, 736,
            "The library: the API's generic functions have methods for "
            "HashDB and TreeDB, which both extend the database class. A "
            "HashDB finds a record through a key's MurmurHash3 digest, "
            "the linear hash and a chain of heap records; a TreeDB keeps "
            "keys in order on a B+ tree or a skip list. The structures "
            "and the substrate under them are copied from vivace-graph. "
            "The kyoto system puts Kyoto Cabinet behind the same API, "
            "for the conformance check and the benchmark.")
    # the add-on systems
    f.box(COL[0], 44, W, 58, "bench",
          ["Kyoto's order test,", "on both engines"], kind="live")
    f.box(COL[1], 44, W, 58, "conformance",
          ["random operations on", "both, compared each step"],
          kind="live")
    f.box(COL[2], 44, W, 58, "kyoto",
          ["Kyoto Cabinet behind", "the same generic functions"],
          kind="live")
    f.box(680, 44, W, 58, "libkyotocabinet",
          ["the C library, through", "cl-kyoto-cabinet"], kind="open")
    f.edge([(620, 73), (680, 73)])
    f.label(650, 66, "C API", anchor="middle")
    f.edge([(110, 44), (110, 26), (530, 26), (530, 44)])
    f.edge([(320, 44), (320, 26)], end=False)
    f.label(425, 20, "the same operations on Kyoto", anchor="middle")
    f.edge([(110, 102), (110, 150)])
    f.edge([(320, 102), (320, 150)])
    f.label(215, 130, "and on these", anchor="middle")
    f.edge([(530, 102), (530, 150)])
    f.label(538, 130, "methods")
    # the API
    f.box(20, 150, 1020, 78, "the API",
          ["api.lisp: 51 generic functions, Kyoto's BasicDB and Cursor "
           "in CLOS. Visitors, compare-and-swap and increments,",
           "bulk operations, matching, status, copy and merge, "
           "snapshots and both cursors are built on them.",
           "Transactions signal not-implemented: crash recovery is "
           "the design's unit 4."], kind="live")
    # the two types and the class they share
    f.box(COL[1], 280, W, 62, "hash-db",
          ["a key's digest finds its", "record; a chain on a clash"],
          kind="live")
    f.box(COL[2], 280, W, 78, "database",
          ["open, close, header.dat;", "a database lock and 1024",
           "key stripes; flock on the dir"], kind="live")
    f.box(COL[3], 280, W, 62, "tree-db",
          ["keys in order, through", "one of two engines"], kind="live")
    f.edge([(320, 228), (320, 280)])
    f.label(328, 256, "methods")
    f.edge([(740, 228), (740, 280)])
    f.label(748, 256, "methods")
    f.edge([(410, 311), (440, 311)])
    f.label(425, 304, "is a", anchor="middle")
    f.edge([(650, 311), (620, 311)])
    f.label(635, 304, "is a", anchor="middle")
    # what HashDB is built from
    f.box(COL[0], 390, W, 62, "murmur3",
          ["a key's 128-bit digest,", "MurmurHash3 x64"], kind="live")
    f.box(COL[1], 390, W, 62, "records",
          ["[next][key len][value len]", "[key][value], in the heap"],
          kind="live")
    f.edge([(260, 342), (260, 366), (110, 366), (110, 390)])
    f.label(185, 360, "digest", anchor="middle")
    f.edge([(320, 342), (320, 390)])
    f.label(328, 368, "records")
    f.edge([(390, 342), (390, 366), (425, 366), (425, 531), (440, 531)])
    f.label(434, 424, "digest to address")
    # TreeDB's engines
    f.box(COL[3], 390, W, 62, "bplus-engine",
          ["the default; a long value", "in a heap record"], kind="live")
    f.box(COL[4], 390, W, 62, "skip-list-engine",
          ["a heap node per record,", "of any size"], kind="live")
    f.edge([(740, 342), (740, 390)])
    f.label(748, 368, "or")
    f.edge([(830, 311), (950, 311), (950, 390)])
    f.label(958, 360, "or")
    # copied from vivace-graph
    f.rect(220, 484, 830, 238, "rg", rx=8)
    f.label(234, 712, "copied from vivace-graph (docs/provenance.md)")
    f.box(COL[2], 500, W, 62, "linear-hash",
          ["16-byte digest to 8-byte", "address, in four files"],
          kind="live")
    f.box(COL[3], 500, W, 62, "bplus-tree",
          ["pages of 1 to 32 KiB", "in the heap"], kind="live")
    f.box(COL[4], 500, W, 62, "skip-list",
          ["nodes in the heap"], kind="live")
    f.edge([(740, 452), (740, 500)])
    f.label(748, 478, "a tree")
    f.edge([(950, 452), (950, 500)])
    f.label(958, 478, "a list")
    f.box(230, 610, 810, 78, "substrate/",
          ["allocator: the heap in heap.dat, with free lists by size;",
           "mmap: files mapped into an address-space reservation;",
           "posix: open, mmap, msync, fsync and flock through CFFI"],
          kind="live")
    f.edge([(320, 452), (320, 610)])
    f.label(328, 584, "allocate, free")
    f.edge([(530, 562), (530, 610)])
    f.label(538, 588, "maps its files")
    f.edge([(740, 562), (740, 610)])
    f.label(748, 588, "the heap")
    f.edge([(950, 562), (950, 610)])
    f.label(958, 588, "the heap")
    return f.svg()


# ================================================================ FIG 2
# A database on disk.  Row 1 (y 40): a HashDB lookup's steps, left to
# right, 170 wide with 40 between them so each edge has room for its
# label.  Below, the directory (a region) with its files under the step
# that reads each: header.dat in column 0, index/ in columns 2-3 (a
# region of its own), heap.dat in column 4, set 20 further right so the
# address edge has room for its label.
def fig_disk():
    f = Fig("dk", 1060, 500,
            "A database on disk, and the path of a HashDB lookup: the key's "
            "digest picks one of 1024 stripe locks under the database "
            "lock; the linear hash, in index/, maps the digest to the "
            "address of a record in heap.dat; the full key is compared "
            "along the chain. A TreeDB takes the same locks and walks from "
            "the structure address in header.dat.")
    f.box(20, 40, 170, 62, "db-get",
          ["a key, as octets or", "a UTF-8 string"], kind="note")
    f.box(230, 40, 170, 62, "%digest",
          ["MurmurHash3 x64, 128-bit;", "all zero becomes ...01"],
          kind="live")
    f.box(440, 40, 170, 62, "with-key-locked",
          ["the database lock shared,", "then 1 of 1024 stripes"],
          kind="live")
    f.box(650, 40, 170, 62, "lhash-get",
          ["the digest's bucket, then", "its overflow chain"], kind="live")
    f.box(880, 40, 160, 62, "%find",
          ["the full key compared;", "next on a clash"], kind="live")
    f.edge([(190, 71), (230, 71)])
    f.label(210, 64, "key", anchor="middle")
    f.edge([(400, 71), (440, 71)])
    f.label(420, 64, "digest", anchor="middle")
    f.edge([(610, 71), (650, 71)])
    f.label(630, 64, "digest", anchor="middle")
    f.edge([(820, 71), (880, 71)])
    f.label(850, 64, "address", anchor="middle")
    # the directory
    f.rect(10, 140, 1040, 344, "rg", rx=8)
    f.label(24, 158, "a database directory, such as words.vch/")
    f.cyl(COL[0], 200, W, 92, "header.dat",
          ["VCAB, type, engine, open,", "record count, structure",
           "address; replaced whole"], kind="store")
    f.rect(430, 172, 410, 246, "rg", rx=6)
    f.label(444, 410, "index/: a HashDB's linear hash")
    f.cyl(COL[2], 200, W, 72, "config.dat",
          ["level, next split, count"], kind="store")
    f.cyl(COL[2], 304, W, 72, "struct.dat",
          ["the table's settings,", "by cl-store"], kind="store")
    f.cyl(COL[3], 200, W, 72, "table.dat",
          ["buckets: 16-byte digest,", "8-byte record address"],
          kind="store")
    f.cyl(COL[3], 304, W, 72, "overflow.dat",
          ["buckets chained from", "a full one"], kind="store")
    f.cyl(880, 200, 160, 120, "heap.dat",
          ["HashDB: records, chained", "by next; TreeDB: B+ tree",
           "pages or skip-list nodes"], kind="store")
    # reads
    f.edge([(670, 102), (670, 126), (530, 126), (530, 200)])
    f.label(538, 150, "level, next split")
    f.edge([(740, 102), (740, 200)])
    f.label(748, 150, "the bucket")
    f.edge([(740, 272), (740, 304)])
    f.label(748, 292, "when full")
    f.edge([(960, 102), (960, 200)])
    f.label(968, 150, "records")
    f.edge([(830, 236), (880, 236)], cls="soft")
    f.label(855, 229, "address", anchor="middle")
    f.edge([(110, 292), (110, 446), (960, 446), (960, 320)], cls="soft")
    f.label(560, 440, "a TreeDB's root", anchor="middle")
    return f.svg()


FIGURES = [("layers", fig_layers), ("disk", fig_disk)]

if __name__ == "__main__":
    write_figures(FIGURES, os.path.dirname(os.path.abspath(__file__)))
