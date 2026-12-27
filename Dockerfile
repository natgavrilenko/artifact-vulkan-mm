# Artifact for "Fixing the Vulkan Memory Model".
#
# Builds an image containing both verification tools and this artifact:
#   * Dat3M (Dartagnan)  -- runs the CAT models on the .litmus tests
#   * Alloy 5.1.0        -- runs the Alloy models on the .test litmus tests
#
#   docker build -t vulkan-artifact .
#   docker run --rm -it vulkan-artifact
#
# Both tool versions are pinned.  Dat3M needs JDK 25 (its pom.xml sets
# maven.compiler.release=25), which Ubuntu 24.04 does not package, so the
# image is based on Temurin rather than plain Ubuntu.

FROM eclipse-temurin:25-jdk

ARG DEBIAN_FRONTEND=noninteractive

# --- pinned tool versions -----------------------------------------------
# Dat3M branch vulkan-final, the revision the paper's results were produced with.
ARG DAT3M_REPO=https://github.com/hernanponcedeleon/Dat3M.git
ARG DAT3M_BRANCH=vulkan-final
ARG DAT3M_COMMIT=3c014275b40f222f73a47564e438a412c9d510f5
# Alloy 5.1.0, the release the Alloy harness is built against.
ARG ALLOY_URL=https://github.com/AlloyTools/org.alloytools.alloy/releases/download/v5.1.0/org.alloytools.alloy.dist.jar
ARG ALLOY_SHA256=a3b43e8ec9967947aea2d5101bd96b3c4eb0d81eb3dc9bba41cc9649349c690a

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

# --- Dat3M ---------------------------------------------------------------
# JVM mode: no GraalVM, so dartagnan runs as dartagnan.jar rather than a
# native binary.  -DskipTests skips Dat3M's own unit tests, not ours.
WORKDIR /opt
RUN git clone --single-branch --branch ${DAT3M_BRANCH} ${DAT3M_REPO} Dat3M \
    && cd Dat3M \
    && git checkout --detach ${DAT3M_COMMIT} \
    && mvn --batch-mode clean install -DskipTests \
    && rm -rf /root/.m2/repository

ENV DAT3M_HOME=/opt/Dat3M
ENV DAT3M_OUTPUT=/opt/Dat3M/output
ENV LD_LIBRARY_PATH=/opt/Dat3M/dartagnan/target/libs/
ENV _JAVA_OPTIONS="-Xmx4g"

# --- Alloy ---------------------------------------------------------------
RUN mkdir -p /opt/alloy \
    && curl -fsSL -o /opt/alloy/org.alloytools.alloy.dist.jar ${ALLOY_URL} \
    && echo "${ALLOY_SHA256}  /opt/alloy/org.alloytools.alloy.dist.jar" | sha256sum -c -

ENV ALLOY_JAR=/opt/alloy/org.alloytools.alloy.dist.jar

# --- artifact ------------------------------------------------------------
COPY . /opt/vulkan-artifact
WORKDIR /opt/vulkan-artifact

CMD ["/bin/bash"]
