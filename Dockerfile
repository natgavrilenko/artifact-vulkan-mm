# Artifact for "Fixing the Vulkan Memory Model".
#
# Builds an image containing both verification tools and this artifact:
#   * Dat3M (Dartagnan)  -- runs the CAT models on the .litmus tests
#   * Alloy 5.1.0        -- runs the Alloy models on the .test litmus tests
#
#   docker build -t vulkan-artifact .
#   docker run --rm -it vulkan-artifact
#
# Every third-party version is pinned in scripts/fetch_third_party.py.
# Dat3M needs JDK 25, which Ubuntu 24.04 does not package, so the image is based
# on Temurin rather than plain Ubuntu.

FROM eclipse-temurin:25-jdk

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        g++ \
        git \
        graphviz \
        make \
        maven \
        python3 \
    && rm -rf /var/lib/apt/lists/*

# --- artifact and its third-party dependencies ---------------------------
COPY . /opt/vulkan-artifact
WORKDIR /opt/vulkan-artifact

# Clones Khronos' Vulkan-MemoryModel and Dat3M at their pinned commits and
# downloads the Alloy jar, checking its SHA-256.
RUN rm -rf third-party && python3 scripts/fetch_third_party.py

# JVM mode: no GraalVM, so dartagnan runs as dartagnan.jar rather than a native
# binary. -DskipTests skips Dat3M's own unit tests; the suites this artifact
# runs are driven by scripts/run_cat_suite.py and scripts/run_cat_spirv.py instead.
RUN cd third-party/Dat3M \
    && mvn --batch-mode clean install -DskipTests \
    && rm -rf /root/.m2/repository

ENV DAT3M_HOME=/opt/vulkan-artifact/third-party/Dat3M
ENV DAT3M_OUTPUT=/opt/vulkan-artifact/third-party/Dat3M/output
ENV LD_LIBRARY_PATH=/opt/vulkan-artifact/third-party/Dat3M/dartagnan/target/libs/
ENV ALLOY_JAR=/opt/vulkan-artifact/third-party/alloy/org.alloytools.alloy.dist.jar
ENV _JAVA_OPTIONS="-Xmx4g"

# Build Alloy tests: build/litmus.exe generates an Alloy model from a .test,
# RunCommandLine runs its commands. The reports run them, they do not build them.
RUN make -C alloy

CMD ["/bin/bash"]
