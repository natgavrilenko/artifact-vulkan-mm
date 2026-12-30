# Fixing the Vulkan Memory Model [Artifact]

This artifact accompanies the paper "Fixing the Vulkan Memory Model".
It contains the formal memory models and litmus tests presented in the paper.
Both models—the original Vulkan memory model and the proposed revision—come in two variants: with and without availability-visibility chains.

All variants are implemented in two formalisms:

- **Alloy**, verified with [Alloy 5.1.0](https://github.com/AlloyTools/org.alloytools.alloy/releases/tag/v5.1.0).
- **CAT**, verified with [Dartagnan](https://github.com/hernanponcedeleon/Dat3M), the verification tool of the Dat3M project.

Note that the two formalisms model read-modify-write (RMW) instructions differently.
The Alloy models represent an RMW instruction as a single event that is both a read (`R`) and a write (`W`).
The CAT models represent an RMW instruction as a read (`R`) and a write (`W`) connected by an `rmw` edge.
The models presented in the paper are based on the CAT models.

Because of this difference, the Alloy models:

- omit constraints MM-27 and MM'-50, which are stated over the `rmw` relation;
- use the event sets `R \ W` and `W \ R` where the paper writes `R` and `W`, in MM-31, MM'-43, MM'-45, MM'-46, and MM'-53.

The CAT models also support a fourth storage class (`sc3`) and its semantics (`semsc3`), which are used in the Dartagnan test suite.
The proposed CAT model does not explicitly define MM'-11 but instead relies on the standard definition in Dartagnan (third-party/Dat3M/cat/stdlib.cat).

## Building with Docker

To build and run the artifact with Docker:

```bash
docker build -t vulkan-artifact .
docker run --rm -it vulkan-artifact
```

## Building without Docker

The artifact can also be built natively on Linux.

- **Common requirements:** `python3`.
- **Alloy requirements:** `g++`, GNU Make, JRE.
- **CAT requirements:** JDK 25, Maven.

Fetch the third-party projects:

```bash
python3 scripts/fetch_third_party.py
```

Build the Alloy tools:

```bash
make -C alloy
```

Build the CAT tools (Dartagnan):

```bash
mvn --batch-mode --file third-party/Dat3M/pom.xml clean install -DskipTests
```

Before running the CAT scripts, set these environment variables in your shell:

```bash
export DAT3M_HOME=$PWD/third-party/Dat3M
export DAT3M_OUTPUT=$DAT3M_HOME/output
export LD_LIBRARY_PATH=$DAT3M_HOME/dartagnan/target/libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
export _JAVA_OPTIONS="$_JAVA_OPTIONS -Xmx4g"
```

## Running tests

Running all tests takes about 1 hour, depending on the hardware and system load:

- **Paper tests:** about 3 minutes for the Alloy version and 3 minutes for the CAT (Dartagnan) version.
- **Original tools' test suites:** about 5 minutes for the Alloy suite, 15 minutes for the Dartagnan litmus suite, and 30 minutes for the Dartagnan SPIR-V suite.

To run the tests presented in the paper:

```bash
python3 scripts/run_alloy_paper.py
python3 scripts/run_cat_paper.py
```

To run the original tools' test suites:

```bash
python3 scripts/run_alloy_suite.py
python3 scripts/run_cat_suite.py
python3 scripts/run_cat_spirv.py
```

## Evaluating output

Each `scripts/run_*.py` script mirrors its stdout and stderr to `output/<script_name>.out` and saves the raw output of the underlying tools to `output/<script_name>.log`.
Each script exits with `0` if all tests pass and `1` otherwise.
The output ends with a summary line like:

```
OK: 24 of 24 tests passed
FAILED: 23 of 24 tests passed, 1 failed
```

A test is one figure in the paper or one test file in a suite.
It passes only if all of its expectations are met under both the original and proposed models, with and without availability-visibility chains.
A test also fails if a tool produces no verdict.

### The paper's figures

The scripts `scripts/run_alloy_paper.py` and `scripts/run_cat_paper.py` print each figure's program, expected results, and tool verdicts.
The CAT report prints each litmus file as it is, including its `filter` clause (which selects the executions to consider) and its `exists` clause (which specifies the final outcome).
The Alloy report prints the program from the `race` test version, which may leave read constraints open; the assertions in the outcome blocks specify those constraints.

The expectations are derived from the paper's claims.
For Alloy tests, they are defined in the test files; for CAT tests, they are read from `cat/paper.expected`.
For each expectation, the script prints `Pass` if the tool's verdict agrees and `Fail` otherwise:

```
  assertion
    ORIGINAL CHAINS   ALLOWED   // Pass
    PROPOSED CHAINS   FORBIDDEN // Fail (ALLOWED)
```

These `Pass`/`Fail` labels indicate only whether the tool's output matches the expectation.
The tools' own outputs in the `.log` file use different terminology: Dartagnan prints `PASS` when a state is reachable or a program is race-free, while Alloy prints `SATISFIABLE` when it finds an execution.
The CAT report uses the paper's wording for expectations: `ALLOWED` or `FORBIDDEN` for the outcome, and `SAFE` or `RACE` for data-race checks.

### The original tools' test suites

The scripts `scripts/run_alloy_suite.py`, `scripts/run_cat_suite.py`, and `scripts/run_cat_spirv.py` check both models against the test suites shipped with the Khronos Alloy model and Dartagnan, using each suite's own expected results.
Each report contains the test file name followed by all checks run for it.
In the CAT (Dartagnan) reports, the checks are grouped by property (`race` or `assertion`, followed by the unrolling bound in the SPIR-V report).
Each line is one check listing the model (`ORIGINAL` or `PROPOSED`), the variant (`CHAINS` or `NOCHAINS`), and the expected result, followed by `Pass` or by `Fail` with the actual result.
Expected results are printed as `SAFE` or `RACE` for data-race checks and as `HOLDS` or `VIOLATED` for assertions.
The Alloy suite stores expectations inside the test files, so its report prints one line per model listing any assertions that do not match their expectations.

As described in Section 5 of the paper, the proposed model is expected to produce a different outcome on seven tests (all seven appear in the Dartagnan suite, and three in the Alloy suite).
Override expectations are read from `alloy/suite.overrides` and `cat/suite.overrides`.
Checks whose expected result is overridden are marked `(overridden)`.

Note that the Dartagnan suite contains 397 tests (147 litmus tests and 250 SPIR-V tests) instead of the 591 reported in Section 5 of the submitted paper.
The paper's number mistakenly included GPUVerify tests that are disabled in Dartagnan's test suite and were never run (mainly because they use unsupported SPIR-V features).
The results reported in the paper are unaffected, and the count will be corrected in the revised version.

## Test syntax

The test files adapt the paper's notation to the tools' syntax:

- Every access names its storage class (e.g., `sc0` or `sc1`), which the paper declares in the program preamble.
- Storage class semantics are written as `semsc0`, `semsc1`, or `semsc2` rather than the paper's `sc0`, `sc1`, or `sc2`, to distinguish them from storage classes.
- Combined storage class semantics flags (e.g., `sc01` in the paper) are split into separate `semsc` flags.
- Atomic accesses carry an `atom` flag in addition to their memory ordering, and in both accesses and barriers the ordering comes before the scope.
- Relaxed atomic accesses have no memory ordering flag, whereas the paper writes `rx`.
- Non-atomic instructions with a scope include an explicit `av` or `vis` flag (omitted in the paper).
- Availability and visibility semantics flags are written as `semav` and `semvis` rather than the paper's `av` and `vis`, to distinguish them from the flags on scoped non-atomic instructions.
- Non-private accesses use `nonpriv` instead of `np`.

Alloy tests write scopes as `scopeqf` rather than `qf`.
CAT tests write the ordering of an acquire-release barrier as `acq_rel` rather than `acq.rel`.

## License

Except where a file states otherwise, the files in this repository are licensed under the MIT License; see [LICENSE](LICENSE).

The following files retain their original copyright and license (as stated in each file):

- `alloy/litmus.cpp`, `alloy/Makefile`, and `alloy/models/*.als` are modified from the Khronos [Vulkan-MemoryModel](https://github.com/KhronosGroup/Vulkan-MemoryModel) repository, under a Creative Commons Attribution 4.0 International License.
- `alloy/RunCommandLine.java` is copied unchanged from the Khronos [Vulkan-MemoryModel](https://github.com/KhronosGroup/Vulkan-MemoryModel) repository, under a Creative Commons Attribution 4.0 International License.
- `cat/models/vulkan_original_common.cat` is modified from the Vulkan memory model of [Dat3M](https://github.com/hernanponcedeleon/Dat3M), under the MIT License.