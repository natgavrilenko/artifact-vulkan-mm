# Provenance and licensing

## What is in this repository

**`alloy/original/` and `alloy/proposed/`** are snapshots of the Alloy model,
harness and litmus suite from
[KhronosGroup/Vulkan-MemoryModel](https://github.com/KhronosGroup/Vulkan-MemoryModel),
with the paper's changes applied.  `original/` carries the model as published by
Khronos; `proposed/` carries the revision described in the paper.  These files
keep their `Copyright (c) ... Khronos Group` headers and their Creative Commons
Attribution 4.0 International license, and the subtree keeps the upstream mix of
LF and CRLF line endings on purpose (see `.gitattributes`).

Two changes were made to both harnesses relative to upstream, so that they build
against Alloy 5.1.0 rather than the 5.0.0 snapshot jar they were written for:

* the hard-coded jar name became the `ALLOY_JAR` variable;
* `RunCommandLine` is compiled from `RunCommandLine.java` by the Makefile,
  instead of using the `.class` files that upstream commits, which were built
  against the older jar.

`RunCommandLine.java` is derived from Alloy's own `ExampleUsingTheCompiler.java`
(MIT, Copyright (c) 2006-2009 Felix Chang) and modified by Khronos; both notices
are in the file.

**`cat/`** holds the two models transcribed into the CAT language.  They were
written by the paper's authors; the original model follows the Khronos Alloy
model closely, and is kept close to it rather than to the paper's presentation.

**`litmus/`** holds the paper's examples in Dat3M's litmus syntax, written by
the paper's authors.

## What is not in this repository

Neither verification tool is redistributed here.  The `Dockerfile` fetches both
at build time, at a pinned version:

* [Dat3M](https://github.com/hernanponcedeleon/Dat3M) — MIT license — cloned at
  a fixed commit.
* [Alloy 5.1.0](https://github.com/AlloyTools/org.alloytools.alloy) — the
  release jar, verified against its SHA-256.

Keeping them out of the repository avoids redistributing third-party binaries,
keeps the repository small and diffable, and leaves each tool's license to the
tool.

## License of the artifact's own files

TODO: not yet chosen.  It has to be compatible with CC-BY-4.0 attribution for
the `alloy/` subtree.
