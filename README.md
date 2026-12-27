# Fixing the Vulkan Memory Model — artifact

This artifact contains the two formal memory models discussed in the paper —
the **original** Vulkan memory model and the **proposed** revision — in two
formalisms, together with the paper's examples as litmus tests:

| | original model | proposed model | verified with |
|---|---|---|---|
| CAT | `cat/vulkan*.cat` | `cat/vulkan-fixed*.cat` | [Dat3M](https://github.com/hernanponcedeleon/Dat3M) |
| Alloy | `alloy/original/spirv.als` | `alloy/proposed/spirv.als` | [Alloy 5.1.0](https://github.com/AlloyTools/org.alloytools.alloy/releases/tag/v5.1.0) |

Both formalisms come in a variant with and without availability-visibility
chains, as the Vulkan specification defines the model in both forms.

## Layout

```
cat/                        CAT models (Figure 4 and Figure 11 of the paper)
  vulkan-common.cat           original model, shared definitions
  vulkan.cat                  original model, no chains
  vulkan-chains.cat           original model, with chains
  vulkan-fixed-common.cat     proposed model, shared definitions
  vulkan-fixed.cat            proposed model, no chains
  vulkan-fixed-chains.cat     proposed model, with chains
litmus/                     the paper's examples, as Dat3M litmus tests
alloy/original/             Alloy model + harness + litmus suite, original model
alloy/proposed/             Alloy model + harness + litmus suite, proposed model
scripts/                    runners
Dockerfile                  builds an image with both tools and this artifact
```

The CAT side keeps a **single** test directory: the same `.litmus` file is run
against every model file and the outcomes are compared, so no test is
duplicated.  The Alloy side needs **two parallel directories** instead,
because the two models do not share a harness: each `tests/*.test` file carries
its own expected result, and `litmus.cpp` — the translator from the test syntax
to Alloy — differs between the models.  The proposed model drops the
per-instruction availability and visibility operations in favour of
scope-implied non-privateness, so the test language itself is not the same in
the two trees.  Keeping them apart avoids one tree silently mis-translating the
other's tests.

## Quick start

```
docker build -t vulkan-artifact .
docker run --rm -it vulkan-artifact

# inside the container
scripts/run-alloy.sh --tier paper          # the paper's examples, both Alloy models
python3 scripts/run-dat3m.py --tier paper  # the paper's examples, both CAT models
```

Both runners take a `--tier`, because the corpus ranges from the paper's two
dozen examples to several hundred tests:

| tier | Alloy | Dat3M |
|---|---|---|
| `paper` | the 24 `tests/_figure-*.test` | the 24 `litmus/figure-*.litmus` |
| `khronos` | — | the official suite, `litmus/VULKAN/KhronosGroup` in Dat3M |
| `full` | the whole suite of each tree, upstream Khronos tests included | every Vulkan litmus test in Dat3M, `litmus/VULKAN` |

The `paper` tier takes minutes.  The `full` tier runs 630 tests against four
model files under two properties, so budget hours and raise `--jobs`, which
defaults to one Dartagnan per core.  On the Alloy side `full` is the default and
matches what each tree's `make runtests` does, which in the proposed tree
excludes the `asserts` target, as upstream has it.

The Docker image pins both tools: Dat3M at a fixed commit of its `vulkan-final`
branch, and the Alloy 5.1.0 release jar, checked against its SHA-256.

## Running without Docker

The Alloy side needs `g++`, GNU make, and a JRE:

```
curl -fLO https://github.com/AlloyTools/org.alloytools.alloy/releases/download/v5.1.0/org.alloytools.alloy.dist.jar
ALLOY_JAR=$PWD/org.alloytools.alloy.dist.jar scripts/run-alloy.sh
```

Each test's expected result is part of the test file, so the harness checks
itself: it derives a `.ref` file per test and diffs Alloy's answer against it.
A mismatch is reported as `Test ... failed`.

The CAT side needs a Dat3M build; see its README for the prerequisites (JDK 25,
Maven, Z3 via JavaSMT).  Then:

```
DAT3M_HOME=/path/to/Dat3M python3 scripts/run-dat3m.py --tier paper
```

This runs every selected test against all four model files under both
verification properties.  The two properties answer the two kinds of claim the
paper makes:

* `--property=program_spec` — the test's `exists` clause is a reachability
  specification, so `PASS` means the weak behaviour is **allowed** and `FAIL`
  means it is **forbidden**.
* `--property=cat_spec` — checks the `racy` flag of the CAT model, so `FAIL`
  means the program has a **data race** and `PASS` that it is race-free.

Each run writes `results/dat3m-<tier>.csv` with every verdict, and
`results/report-<tier>.md` with two comparisons:

* **the original model against Dat3M's own expected results**, taken from the
  `VULKAN-{Assertions,Races}{,-Chains}-expected.csv` files in the Dat3M
  checkout, honouring its `dartagnan-skip.csv`.  Nothing here is authored by
  this artifact, so a mismatch points at the setup or at a change upstream
  rather than at the paper.  The `paper` tier has no such expectations, since
  those tests are not Dat3M's.
* **the original model against the proposed one**, per chains setting.  This is
  the paper's claim: the revision changes the verdict on the reported anomalies
  and leaves the rest of the suite alone.  The report lists every test whose
  verdict differs, so no second table of expected results has to be maintained
  for the proposed model.

## The paper's examples

Figures 4 and 11 are the models themselves and have no tests.  Figure 13 is a
theoretical pattern rather than a single program, and so has no test either.

| Figure | Test | What the paper claims |
|---|---|---|
| 1(a) | `figure-1-a` | forbidden — matching storage class semantics |
| 1(b) | `figure-1-b` | allowed — mismatching semantics |
| 1(c) | `figure-1-c` | forbidden — combined semantics |
| 2 | `figure-2-1` (no flags), `figure-2-2` (with `semav`/`semvis`) | forbidden with the avvis flags, allowed without |
| 3 | `figure-3` | forbidden with chains support, allowed without |
| 5 | `figure-5-a` (before), `figure-5-b` (after lowering) | (a) forbidden originally, allowed in the proposed model; (b) allowed |
| 6 | `figure-6-1` (no flags), `figure-6-2` (with flags) | originally forbidden with the flags; always allowed in the proposed model |
| 7 | `figure-7` | data race originally, safe in the proposed model |
| 8 | `figure-8` | data race originally, safe in the proposed model |
| 9 | `figure-9` | allowed originally, forbidden in the proposed model |
| 10 | `figure-10` | forbidden originally, allowed in the proposed model (chains) |
| 12 | `figure-12` | forbidden — locally unused semantics still synchronize |
| 14 | `figure-14-a` (before), `figure-14-b` (after lowering) | (a) forbidden originally, allowed in the proposed model; (b) allowed |
| 15 | `figure-15-1` (qf, no flags), `figure-15-2` (qf, flags), `figure-15-3` (wg, flags), `figure-15-4` (wg, flags, shared subgroup) | originally forbidden with the flags, and only for particular scope and grid combinations; always allowed in the proposed model (chains) |
| 16 | `figure-16` | data race originally, safe in the proposed model |
| 17 | `figure-17-1` (`semav`), `figure-17-2` (`semav`+`semvis`) | originally forbidden once the visibility flag is added; always allowed in the proposed model (chains) |

Beyond the paper's examples, each Alloy tree also carries the upstream Khronos
litmus suite, so both models are checked against the official tests as well.

## Provenance and licensing

See [NOTICE.md](NOTICE.md).
