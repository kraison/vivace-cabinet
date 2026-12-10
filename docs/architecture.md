# vivace-cabinet architecture

Drawn from `main` at `d42edbe`, 2026-12-09. The figures are SVGs drawn by
`docs/architecture/figures.py`, with every box placed by hand, using
the shared helpers in `svgfig.py` (vendored from the diagrams skill).
When a change alters what a figure shows, edit its function, run
`python3 docs/architecture/figures.py`, look at the result, and update
this page's date and commit.

vivace-cabinet is a library: it runs in its caller's threads and opens
no sockets. Its structures and substrate are copied from vivace-graph
(`docs/provenance.md`); the rest is new.

## The library

![The library: the API's generic functions have methods for HashDB and
TreeDB, which both extend the database class. A HashDB finds a record
through a key's MurmurHash3 digest, the linear hash and a chain of heap
records; a TreeDB keeps keys in order on a B+ tree or a skip list. The
structures and the substrate under them are copied from vivace-graph.
The kyoto system puts Kyoto Cabinet behind the same
API.](architecture/layers.svg)

Read top to bottom, each layer is built on the ones below it, and
`vivace-cabinet.asd` loads them in that order:

- **The add-on systems.** `vivace-cabinet/kyoto` defines the API's
  methods over Kyoto Cabinet's C API, through cl-kyoto-cabinet.
  `vivace-cabinet/conformance` runs random operation sequences on both
  and compares each step; `vivace-cabinet/bench` runs Kyoto's order
  test on both. Only these need libkyotocabinet.
- **The API** (`api.lisp`): the generic functions, Kyoto's `BasicDB`
  and `Cursor` in CLOS. The operation files (`visitors.lisp`,
  `atomic-ops.lisp`, `bulk.lisp`, `match.lisp`, `admin.lisp`,
  `snapshot.lisp`, the two cursor files) are built on them, mostly
  through one visit of a key. `transactions.lisp` signals
  `transactions-not-implemented`.
- **The database class** (`database.lisp`): opening and closing,
  `header.dat`, the database lock, 1024 stripe locks chosen by a key's
  digest, and the advisory `flock` on the directory (`dir-lock.lisp`).
  Both locks are `fair-lock.lisp`'s. A per-key call holds the database
  lock shared and its key's stripe; a whole-database call holds the
  database lock exclusive.
- **HashDB** (`hash-db.lisp`): a key's 128-bit MurmurHash3 digest
  (`murmur3.lisp`) is the linear hash's key, and its value the address
  of a record in the heap (`records.lisp`). Keys that share a digest
  chain through the record's `next`.
- **TreeDB** (`tree-db.lisp`): keys in order through `tree-engine.lisp`'s
  protocol, on `bplus-engine.lisp` (the default) or
  `skip-list-engine.lisp`. TreeDB digests a key too, only to choose its
  stripe.

The figure leaves out the error conditions (`errors.lisp`) and the
ECL shim for cl-store (`structures/cl-store-ecl.lisp`).

*Drawn from:* `vivace-cabinet.asd`, `api.lisp`, `database.lisp`,
`hash-db.lisp`, `records.lisp`, `tree-db.lisp`, `bplus-engine.lisp`,
`skip-list-engine.lisp`, `kyoto/db.lisp`, `docs/provenance.md`.

## On disk, and the path of a lookup

![A database on disk, and the path of a HashDB lookup: the key's digest
picks one of 1024 stripe locks under the database lock; the linear hash,
in index/, maps the digest to the address of a record in heap.dat; the
full key is compared along the chain. A TreeDB takes the same locks and
walks from the structure address in header.dat.](architecture/disk.svg)

A database is a directory. Every database has two files:

- **`header.dat`**: the magic `VCAB`, the format, the type (hash or
  tree), whether a writer has it open, the engine, the record count, and
  a TreeDB's structure address. It is replaced whole by a rename, so a
  crash leaves the old header or the new one.
- **`heap.dat`**: the heap the allocator manages. A HashDB keeps its
  records there, each `[next][key length][value length][key][value]`
  with 8-byte fields; a TreeDB keeps its B+ tree pages, or its
  skip-list nodes, and any value too long for a page.

A HashDB also has `index/`, its linear hash: `config.dat` (the level,
the next bucket to split and the count), `struct.dat` (the table's
settings, written by cl-store), and the two sparse files `table.dat`
(buckets of a 16-byte digest and an 8-byte record address) and
`overflow.dat` (the buckets a full one chains to). A split or a removal
rewrites a bucket in place, which is why a kill during one can lose
records (README, "Limits").

The figure shows `db-get` on a HashDB; a write takes the stripe
exclusive instead of shared. It leaves out the open-time checks (the
lock on the directory, a header's open flag, files shorter than their
contents say) and `header.tmp`, the header's replacement before the
rename.

*Drawn from:* `database.lisp` (`%header-octets`, `with-key-locked`),
`hash-db.lisp` (`%digest`, `%find`, `db-get`), `records.lisp`,
`structures/linear-hash.lisp` (`make-lhash`), `bplus-engine.lisp`,
`tree-db.lisp`.
