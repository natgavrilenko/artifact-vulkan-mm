# Copyright (c) 2017-2019 Khronos Group. This work is licensed under a
# Creative Commons Attribution 4.0 International License; see
# http://creativecommons.org/licenses/by/4.0/

# Modified from https://github.com/KhronosGroup/Vulkan-MemoryModel/blob/main/alloy/Makefile

# Builds the two programs the report scripts drive:
#
#   build/litmus.exe            turns a .test into an Alloy model and the
#                               expected results, one command per assertion
#   build/RunCommandLine.class  runs every command in a generated model and
#                               prints a verdict for each
#
# scripts/run_alloy_paper.py and scripts/run_alloy_suite.py run the tests themselves, so
# nothing here knows about suites or models.  "make asserts" is the exception:
# it checks the models' own assertions, which no report covers.

ALLOY_JAR ?= ../third-party/alloy/org.alloytools.alloy.dist.jar

models = original proposed

module.original = vulkan_original
module.proposed = vulkan_proposed

all: build/litmus.exe build/RunCommandLine.class

build:
	@mkdir -p $@

build/litmus.exe : litmus.cpp | build
	g++ litmus.cpp -std=c++11 -Wall -o build/litmus.exe

build/RunCommandLine.class: RunCommandLine.java | build
	javac -cp "$(ALLOY_JAR)" -d build RunCommandLine.java

clean:
	@rm -rf build

ifneq (,$(findstring Windows, $(OS)))
    JAVACPSEPARATOR = ;
else
    JAVACPSEPARATOR = :
endif

alloy = java -cp "$(ALLOY_JAR)$(JAVACPSEPARATOR)build$(JAVACPSEPARATOR)." RunCommandLine

define assert_rules
Assert%.$(1): build/RunCommandLine.class
	@echo "$$@"
	@printf "open $$(module.$(1))\ncheck Assert$$* for 8 but 1 Exec" > build/$$@.als
	@echo "NOSOLUTION" > build/$$@.ref
	@$$(alloy) build/$$@.als > build/$$@.out
	@diff --strip-trailing-cr build/$$@.ref build/$$@.out || echo "Test $$@ failed"
endef
$(foreach m,$(models),$(eval $(call assert_rules,$(m))))

asserts-original: AssertLocordSameLoc.original AssertLocordAcyclic.original \
	AssertLocordComplete1.original AssertLocordComplete2.original AssertVisTo.original
asserts-proposed: AssertLocordComplete1.proposed AssertLocordComplete2.proposed \
	AssertNoSwSelf.proposed
asserts: asserts-original asserts-proposed

.PHONY: all asserts asserts-original asserts-proposed clean
