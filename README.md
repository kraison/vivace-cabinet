# vivace-cabinet

A Kyoto Cabinet-style key-value store in Common Lisp, built from
[vivace-graph](https://github.com/kraison/vivace-graph)'s on-disk
structures: a memory-mapped heap, a linear hash, a skip list and a B+ tree.
The design is in `docs/superpowers/specs/2026-10-16-vivace-cabinet-design.md`;
the architecture, in two figures, is in `docs/architecture.md`.

**Status:** HashDB and TreeDB (unit 2) have Kyoto Cabinet's database
API except transactions: records, cursors, visitors, compare-and-swap
and increments, bulk operations, matching, status, copying, merging and
snapshots. Unit 3 benchmarks them against Kyoto Cabinet.

## Use

    (vivace-cabinet:with-db (db "/var/data/words.vch")
      (vivace-cabinet:db-set db "apple" "red")
      (vivace-cabinet:db-get db "apple" :as :string))   ; => "red"

A database is a directory (a trailing `/` is added): `header.dat`,
`heap.dat`, and the index in `index/`. A HashDB's index is two sparse
files of 1000 MiB each, `table.dat` and `overflow.dat`, which take disk
only as they fill; `db-copy` keeps them sparse. Keys and values are
octet vectors;
strings are stored as UTF-8 and read back with `:as :string`, which
signals `invalid-argument` on bytes that are not UTF-8. One handle may
have a database open for writing, or any number for reading, in this
process or others; an open that conflicts signals `open-error` (an
advisory `flock` on the directory, which network filesystems may not
honour). A reader maps the files read-only, so it can open a database
whose files it may not write.

`open-db` takes `:mode`, a list of `:reader` or `:writer` plus any of
`:create`, `:truncate`, `:autosync` (default `(:writer :create)`), and
tuning keywords. `:buckets` and `:max-locks` for the index and
`:heap-size` apply when the database is created (or truncated) and are
ignored at later opens, which read them from the files;
`:heap-reservation` (default 64 GiB of address space the heap may grow
into in one session) applies at every open. A writer's `:truncate`
empties the database, or discards one left incomplete by a crash while
creating; opening an incomplete database otherwise signals
`open-error`, as does opening one whose files are shorter than their
contents say.

`db-synchronize` flushes the files to the operating system and writes
the header, which holds the record count; with `:hard t` it forces both
to the device (`msync`, `fsync`), as `close-db` does. `:autosync`
synchronizes after each write that succeeds. The header is replaced by
a rename, so a crash leaves the old header or the new one, never a torn
one.

A TreeDB keeps its records in key order:

    (vivace-cabinet:with-db (db "/var/data/words.vct" :type :tree)
      (vivace-cabinet:db-set db "pear" "green")
      (vivace-cabinet:db-set db "apple" "red"))

`:type :tree` chooses TreeDB when creating, as does `:engine` on its own;
an existing database opens as whatever it is, and a `:type` or `:engine`
that does not match it signals `open-error`. A writer's `:truncate` keeps
the type and engine unless `:type` or `:engine` names others. TreeDB
takes `:engine` (`:bplus-tree`, the default, or `:skip-list`),
`:page-size` (B+ tree pages of 1024 to 32768 bytes, 4096 by default),
`:comparator` (a strict less-than on octet vectors; the default,
`octets<`, is unsigned byte order) and the heap keywords. A keyword for
the other type (`:buckets` on a TreeDB, `:comparator` on a HashDB), or
one `open-db` does not know, signals `invalid-argument`. `:page-size`,
like the other creation-time tuning, is ignored when an existing
database opens.

As in Kyoto Cabinet, an operation that fails for an ordinary reason (adding
a key that exists, removing one that doesn't, writing to a reader, a
compare-and-swap that finds another value) returns NIL, and
`(db-error db)` says why: `:duplicate-record`, `:no-record`,
`:no-permission` or `:logic`. Real problems signal `vivace-cabinet-error`
subclasses: `open-error`, `invalid-argument`, `key-too-long`,
`system-error` (a file the copy and snapshot calls cannot read, write
or rename), `reservation-exhausted`, `not-implemented` and its subclass
`transactions-not-implemented`. An `open-error` raised by a failure in
the files keeps that condition under `open-error-cause`, so a caller
can tell a permission problem from a damaged file.
`db-check` returns the value's size. `db-size` returns the bytes the
database has used so far: the heap's extent and, on a HashDB, the
index's buckets and overflow. It is a high-water mark, as Kyoto's file
size is: removing records frees their space for reuse without lowering
it. It is not the files' size (the index files are sparse).

## Cursors

    (vivace-cabinet:with-cursor (cur db)
      (when (vivace-cabinet:cursor-jump cur)
        (loop for k = (vivace-cabinet:cursor-get-key cur :as :string :step t)
              while k
              do (print k))))

`cursor-jump` moves to the first record, or on a TreeDB to the first at or
after a key; `cursor-jump-back` to the last, or the last at or before a
key; `cursor-step` and `cursor-step-back` move one record. `cursor-get`
returns the current key and value (`cursor-get-key` and `cursor-get-value`
one of them), `cursor-set-value` replaces the value, and `cursor-remove`
and `cursor-seize` remove the record and move to the next (after a
backward move, to the previous). With `:step t`, `cursor-get`,
`cursor-get-key` and `cursor-get-value` read the record and then move past
it the way the cursor last moved, in one call. A move past either end
returns NIL with `:no-record`. Cursors behave as Kyoto Cabinet's do. If
another call removes a cursor's record, the cursor's next read, edit or
step acts on the record after it, whichever way the cursor last moved, so
a backward walk can read a record twice while other threads remove
records, and on a TreeDB a read followed by a separate `cursor-step` can
skip the record after one removed in between (a HashDB step from a
removed record lands on the record after it, as Kyoto's does). A walk
that reads with `:step t` misses no record that other threads leave
alone; the matches and `db-merge` walk that way.
`db-clear` leaves every cursor on no record until it jumps again. A TreeDB
cursor holds its position as a key, so other threads' changes leave it
valid. Give each thread its own cursor; `with-cursor` releases its cursor
when its body exits.

A HashDB cursor moves forward only, in no useful order, as in Kyoto
Cabinet: `cursor-jump-back` and `cursor-step-back` signal
`not-implemented`, and `cursor-jump` with a key lands on that key's
record. It reads the index a bucket at a time, so a record that a
concurrent writer's bucket split moves can be seen twice or missed, so
a `db-merge` from a HashDB being written can store a record twice or
miss it; under `:append`, a record stored twice is appended twice.

## Visitors and the rest of the API

    (vivace-cabinet:db-accept
     db "apple"
     (lambda (key value)
       (declare (ignore key))
       (if value (concatenate 'string value "!") :nop))
     :as :string)

A visitor is a function of a key and its value (NIL when the key is
absent) whose answer says what becomes of the record: NIL or `:nop`
keeps it, `:remove` removes it, and anything else is the new value.
`db-accept` visits one key, and `db-accept-bulk` a list of keys in order,
holding all of them for the whole call: other threads see none of the
keys change until it ends, but a visitor's error leaves the keys before
it changed, as in Kyoto Cabinet. `:writable nil` visits without changing
anything, the only kind of visit a reader allows. A visitor runs while
the database holds its key's lock, so it must not use the database: a
call on it from the visitor's thread signals `invalid-argument` instead
of waiting for itself. Another database is fine.

`db-cas` stores a new value only when the old one is as given (NIL: the
key must be absent; a new value of NIL removes the record).
`db-increment` adds to an 8-byte big-endian integer, and
`db-increment-double` to a double stored as Kyoto Cabinet stores one
(the integral part, then the fraction in units of 10^-15, 8 bytes each,
with the fraction rounded as Kyoto's x87 long double arithmetic rounds
it), so the bytes are those Kyoto writes on x86-64; `:orig` is an absent
key's starting value. One difference: a `db-increment` whose result is
exactly the most negative 64-bit integer returns it, where Kyoto stores
it but reports failure with `:logic`, that being its failure value.

`db-set-bulk` stores an alist of keys and values (a key given twice
takes its last value) and returns how many it stored; `db-get-bulk`
returns an alist of the keys it finds; `db-remove-bulk` returns how many
it removed. Each holds its keys for the whole call unless given
`:atomic nil`; neither way is all-or-nothing, so a key too long for a B+
tree partway leaves the earlier keys stored. On a reader, both writes
fail with `:no-permission`, even with no records.

`db-iterate` visits every record while holding the whole database:
other threads wait until it ends, as in Kyoto Cabinet, and get their
turn before the next whole-database call.
`db-scan-parallel` visits every record from `:threads` threads (4; at
most 127, as in Kyoto Cabinet) at once, read-only, also holding the
database. Its visitor runs on new threads, so it sees special variables'
global values, not the caller's bindings;
`bordeaux-threads:*default-special-bindings*` passes bindings to them. `cursor-accept` visits a
cursor's record, and with `:step t` moves on.

`db-match-prefix`, `db-match-regex` (CL-PPCRE syntax, matched against
keys read as UTF-8) and `db-match-similar` (Levenshtein distance in
bytes, or in characters with `:utf t`; nearest first) return lists of
keys, at most `:max` of them (NIL, or a natural number). On a TreeDB in
byte order, `db-match-prefix` reads only the matching keys and returns
them in order; every other match reads every key.

`db-status` returns a plist describing the database. `db-occupy` calls a
function with the database's path, record count and size while holding
it. `db-copy` copies the database's files into a new directory outside
it, which opens as a database of its own; each file keeps its mode,
and the index's sparse files their holes, which the copy skips rather
than reads. `db-merge` stores other databases'
records by `:mode` (`:set`, `:add`, `:replace` or `:append`), one source
after another, so under `:set` a key in several sources takes the last
one's value.

`db-dump-snapshot` writes every record to one file, and `db-load-snapshot`
stores a snapshot's records into a database of either type, reading the
whole file first, so a snapshot cut short or holding a key too long for
the database signals and stores nothing. A dump goes
through `PATH.tmp`, so one that fails leaves the snapshot already at
`PATH` as it was. The format is vivace-cabinet's own: 8 magic bytes, then
each record's key length and value length (8 bytes each, little-endian),
key and value, and a key length of 2^64-1 at the end.

Version 1 has no transactions: `db-begin-transaction`,
`db-begin-transaction-try`, `db-end-transaction` and `with-transaction`
signal `transactions-not-implemented`.

## Kyoto Cabinet behind the same API

The `vivace-cabinet/kyoto` system opens a Kyoto Cabinet database and
answers vivace-cabinet's generic functions for it. It goes through
[cl-kyoto-cabinet](https://github.com/kraison/cl-kyoto-cabinet), which
needs Kyoto Cabinet 1.2.80's library:

    (let ((db (vivace-cabinet-kyoto:open-kyoto-db "/var/data/words.kct")))
      (vivace-cabinet:db-set db "apple" "red")
      (vivace-cabinet:close-db db))

The file's extension picks the type (`.kch` HashDB, `.kct` TreeDB).
`:mode` takes vivace-cabinet's modes, and `:tuning` Kyoto's tuning
parameters, as in `'(:bnum 2000000)`. It covers the record operations,
increments, compare-and-swap, bulk operations, matching, `db-count`,
`db-size`, `db-clear` and cursors, with Kyoto's reasons from `db-error`.
Kyoto's match calls take and return C strings: a pattern holding a zero
byte signals `invalid-argument`, and a stored key holding one comes back
cut off at it. `close-db` frees Kyoto's database, as `kcdbdel` does:
call it only when no other thread is using the database, as the
benchmark does by joining its threads first. The conformance check and
the benchmark use it.

## Benchmark

`bench/run.sh` runs Kyoto Cabinet's order test on Kyoto Cabinet (its
own programs, and from Lisp through `vivace-cabinet/kyoto`) and on
vivace-cabinet's three engines, and writes a report;
`docs/benchmarks/README.md` says how, and what each number means.
`bench/run.sh --quick` checks the harness in a few minutes.

## Logging

The library logs through log4cl under the category `vivace-cabinet`. At
log4cl's default level nothing is written in normal use: an error the
library signals is not logged as well, and the structures' tracing is
at debug level. Two things are logged at error level: a memory fault
on a mapped file, which is retried, and an error swallowed while
acquiring a write lock. `(log:config '(vivace-cabinet) :off)` silences
the library and `(log:config '(vivace-cabinet) :debug)` turns the
tracing on.

## Limits

- **No crash safety.** Writes go straight to shared memory maps and reach
  the device at `close-db` and `db-synchronize :hard t`; a crash
  mid-write can leave a structure inconsistent. A writer that exits
  without `close-db` leaves its records, and the next open counts them
  again by walking the whole index. The next item is the exception.
- **A kill during a split or a removal can lose older records.** A
  HashDB's index is a linear hash. When an insert makes it split a
  bucket, and when a record is removed, it empties a bucket in the
  mapped file and writes the bucket's records back one at a time. A
  writer killed in between can lose records stored long before, not
  only the one it was writing. vivace-graph lost records this way in
  the same code and fixed it in 5.2.1 with a journal
  ([vivace-graph#543](https://github.com/kraison/vivace-graph/issues/543)).
  This library has not taken that fix: crash recovery is the design's
  unit 4. TreeDB has no linear hash.
- **Address space.** Each mapped file reserves 8 times its size, at least
  1 GiB, of virtual address space: about 17 GiB per linear hash. A
  database's heap reserves `:heap-reservation` (64 GiB by default), so
  an open HashDB holds about 81 GiB and an open TreeDB 64 GiB. Limits on
  address space (`ulimit -v`) count these.
- **Growth stops at the reservation.** A database's heap cannot grow
  past `:heap-reservation` until it is reopened, and each of a HashDB's
  linear-hash files stops at 8000 MiB; the write signals
  `reservation-exhausted` and the database stays usable. A B+ tree put
  that splits a page first takes a page per level of the tree, plus one,
  from the heap, and signals when the reservation has not got them all,
  though the split itself may need one: the price of a put that signals
  with the tree as it was, never half split. Using the structures
  directly, bind
  `vivace-cabinet::*mmap-reservation-multiplier*` or
  `vivace-cabinet::*mmap-min-reservation*` before creating or opening to
  reserve more.
- **B+ tree keys.** A key longer than a quarter page (1024 bytes at the
  default page size) signals `key-too-long`. A value goes in a heap
  record outside the page when it and its key exceed a quarter page.
- **The structures take their codecs as keywords.** `make-skip-list` and
  `make-bplus-tree` take `:key-serializer`, `:key-deserializer`,
  `:value-serializer` and `:value-deserializer`; one omitted is NIL or
  vivace-graph's `serialize`, which is not copied, so the first
  operation fails with an undefined function. The engines pass theirs.
- **Comparators are not stored.** Open a TreeDB with the same
  `:comparator` every time; another order misplaces records silently.
- **A comparator may equate only identical keys.** Per-key locks and the
  skip list's nodes go by a key's bytes, so under a comparator that holds
  two different byte strings equal (a case-insensitive one, say)
  `db-add`, `db-replace`, `db-append`, `db-seize`, the visitors and
  compare-and-swap are not atomic between those keys, and skip-list puts
  of them can collide.
- **The skip list frees removed records at close.** On the skip-list
  engine, removing or replacing a record unlinks it at once but frees
  its space only at `close-db`, or at `db-clear`, which empties the heap.
- **Skip-list cursors can miss a key being replaced.** The skip-list
  engine replaces a value by removing and re-adding its record, so a
  cursor passing that key at that moment does not see it.
- **Appending copies the value.** `db-append` writes a new record each
  time, and the heap keeps freed records of the sizes a value passed
  through: a value grown 1000 bytes at a time to 300 KB leaves about
  4 MB of heap. Records over 512 bytes take up to 25% more than their
  size, so freed space fits records of similar size.
- **Locations are directories ending in `/`.** The linear hash builds file
  names both ways; a location without the slash scatters its files.
- **Tested on SBCL only.** The copied code keeps its CCL, ECL and LispWorks
  branches, untested here.
- **Files are not interchangeable with vivace-graph's**: the linear hash's
  `struct.dat` stores package-qualified symbols.

## Testing

From this directory, with Quicklisp:

    sbcl --non-interactive --load ~/quicklisp/setup.lisp \
      --eval '(push (truename "./") asdf:*central-registry*)' \
      --eval '(ql:quickload :vivace-cabinet/test)' \
      --eval '(asdf:test-system :vivace-cabinet)'

The process exits non-zero if any test fails. Loading the tests fails
if a test file redefines a library function or macro: the test package
imports every library symbol, so a helper named like one would replace
it. One linear-hash test copies
a hash's two sparse 1000 MiB files without keeping them sparse, so the
temp directory needs about 2 GB free; where `/tmp` is a small tmpfs, run
with `TMPDIR=/var/tmp`.

The conformance check runs random sequences of operations on
vivace-cabinet and on Kyoto Cabinet, and fails on any difference in a
result or a `db-error` reason; `docs/conformance.md` says what it
compares. It needs Kyoto Cabinet 1.2.80 and cl-kyoto-cabinet, here
checked out in `~/work/cl-kyoto-cabinet`:

    sbcl --non-interactive --load ~/quicklisp/setup.lisp \
      --eval '(push (truename "./") asdf:*central-registry*)' \
      --eval '(push (merge-pathnames "work/cl-kyoto-cabinet/"
                                     (user-homedir-pathname))
                    asdf:*central-registry*)' \
      --eval '(ql:quickload :vivace-cabinet/conformance)' \
      --eval '(asdf:test-system :vivace-cabinet/conformance)'

## Provenance and licence

Copied code, and exactly what was copied, is listed in
`docs/provenance.md`. MIT licence; see `LICENSE`.
