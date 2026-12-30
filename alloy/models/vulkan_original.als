// Copyright (c) 2017-2019 Khronos Group. This work is licensed under a
// Creative Commons Attribution 4.0 International License; see
// http://creativecommons.org/licenses/by/4.0/

// Original Vulkan memory model
// Modified from the original Khronos Vulkan memory model
// https://github.com/KhronosGroup/Vulkan-MemoryModel/blob/main/alloy/spirv.als

// This model is semantically identical to the Khronos model, except the
// addition of a new storage class SC2 and its semantics SEMSC2. The relation
// definitions have been slightly reformulated for presentation in the paper.

open util/relation

pred is_acyclic[r : E -> E] {
  acyclic[r, E]
}

pred strict_partial_order[r : E -> E] {
  is_acyclic[r]
  transitive[r]
}

pred is_equivalence[r : E -> E, s : set E] {
  equivalence[r, s]
  r in s -> s
}

// Set to relation (the [_] operator in Herd)
fun stor[s : set E] : E -> E {
  s <: iden
}

// A chain of two or more hops through a relation
fun twoplus[r : E -> E] : E -> E {
  r . ^r
}

// Reduce a transitive closure to immediately related events
fun imm[r : E -> E] : E -> E {
  r - (r . ^r)
}

// Reflexive closure (the ? operator in Herd)
fun rc[r : E -> E] : E -> E {
  r + (E <: iden)
}

// Relation and inverse
fun rai[r : E -> E] : E -> E {
  r + ~r
}

// An event (instruction)
sig E {}

// An execution
sig Exec {
  EV : set E, // Everything
  W, R, F : set E, // Write, Read, Fence
  A, ACQ, REL : set E, // Atomic, Acquire, Release
  SC0, SC1, SC2 : set E, // Storage classes 0, 1, 2
  SC01, SC02, SC12, SC012 : set E, // Storage class unions
  SEMSC0, SEMSC1, SEMSC2 : set E, // Storage class semantics 0, 1, 2
  SEMSC01, SEMSC02, SEMSC12, SEMSC012 : set E, // Storage class semantics intersections
  SCOPESG, SCOPEWG, SCOPEQF, SCOPEDEV : set E, // Subgroup, Workgroup, Queue Family, Device scopes
  SG, WG, QF, DV : set E, // Cumulative scopes, including all broader scopes
  CBAR : set E, // Control Barrier
  RFINIT : set E, // Reads that read-from the initial value
  SEMAV, SEMVIS : set E, // Availability and Visibility semantics
  AVDEVICE, VISDEVICE : set E, // Availability and Visibility operations by host
  NONPRIV : set E, // Non-Private memory access

  // Relations statically defined by a program
  sthd : E -> E, // Same-Thread
  immpo : E -> E, // Program Order, only immediate neighbors
  ssg, swg, sqf : E -> E, // Same Subgroup, Workgroup, or Queue Family
  ssw : E -> E, // System-Synchronizes-With by host
  scbarinst : E -> E, // Same Control Barrier dynamic instance
  pgmsloc : E -> E, // Same-Location specified in program source (see also sloc)
  pgmsref : E -> E, // Same-Reference specified in program source (see also sref)
  chains : E -> E, // Controls whether availability-visibility chains are supported,
                   // equal to EV -> EV (if chains are supported) or stor[EV] (if not)

  // Derived static relations
  po : E -> E, // Program Order (^immpo)
  sc2sem, sem2sc : E -> E, // Mappings (SC -> SEM) and (SEM -> SC)
  inscope : E -> E, // Events in each other's memory scope
  mutordatom : E -> E, // Mutually ordered atomics (same reference and inscope)
  sloc : E -> E, // Same-Location (transitive closure of pgmsloc)
  sref : E -> E, // Same-Reference (transitive closure of pgmsref, subset of sloc)

  // Dynamic relations established at runtime
  rf : E -> E, // Read-From
  fr : E -> E, // From-Read
  asmo : E -> E, // Atomic Scoped Modification Order
  rs : E -> E, // Release Sequence
  swra : E -> E, // Synchronizes-With via Release-Acquire atomics
  swbar : E -> E, // Synchronizes-With via Control Barriers
  sw : E -> E, // Synchronizes-With
  ithb0, ithb1, ithb2 : E -> E, // Inter-Thread-Happens-Before for storage class 0, 1, 2
  ithb01, ithb02, ithb12, ithb012 : E -> E, // Inter-Thread-Happens-Before
                                            // mapping multiple storage classes
  hb : E -> E, // Happens-Before

  // Availability-visibility chains
  avvisinc : E -> E, // Availability-Visibility Increment
  apo, ahb : E -> E, // Auxiliary relations combining avvisinc with po and hb
  avsg, avwg, avqf, avdv : E -> E, // Availability chains in Subgroup, Workgroup,
                                   // Queue Family, and Device scopes
  vissg, viswg, visqf, visdv : E -> E, // Visibility chains in Subgroup, Workgroup,
                                       // Queue Family, and Device scopes

  // Location-Ordered, Data-Race, and Visible-To
  locord : E -> E, // Location-Ordered
  dr : E -> E, // Data-Race
  visto : E -> E, // Visible-To
} {

  // Base relations

  // Events are either Reads, Writes, Fences, Barriers, or AVDEVICE/VISDEVICE operations
  EV = R + W + F + CBAR + AVDEVICE + VISDEVICE

  // Memory accesses are disjoint from Fences and Barriers
  // NOTE: Some CBARs are Fences
  no ((R + W) & (F + CBAR))

  // Program Order is a transitive closure of immpo
  po = ^immpo

  // Program Order is a subset of Same-Thread
  po in sthd

  // Program Order is acyclic
  is_acyclic[po]

  // Program Order relates everything in a thread
  (sthd - iden) = rai[po]

  // Same-Location is the transitive closure of the immediate pgmsloc
  // and its inverse plus the identity relation over Reads and Writes
  sloc = ^(rai[pgmsloc]) + stor[R + W]

  // Same-Location is an equivalence relation over Reads and Writes
  is_equivalence[sloc, R + W]

  // Same-Reference is the transitive closure of the immediate pgmsref
  // and its inverse plus the identity relation over Reads and Writes,
  // restricted to Same-Location
  sref = sloc & (^(rai[pgmsref]) + stor[R + W])

  // Inclusion of Thread, Subgroup, Workgroup, and Queue Family
  sthd in ssg
  ssg in swg
  swg in sqf

  // Same-Scope relations are equivalence relations
  is_equivalence[sthd, EV]
  is_equivalence[ssg, EV]
  is_equivalence[swg, EV]
  is_equivalence[sqf, EV]

  // Read-From maps writes to same-location reads that don't read the initial value
  rf in (W -> (R - RFINIT)) & (sloc - iden)

  // Read-From is one-to-one
  rf . ~rf in iden

  // Only Reads may read from the initial value
  RFINIT in R

  // All reads must read from some write or from the initial value; the size
  // of rf and RFINIT must be equal to the size of R
  #(rf + (stor[RFINIT])) = #R

  // Atomic Scoped Modification Order is a strict partial order
  strict_partial_order[asmo]

  // Read-Modify-Write is Atomic
  (R & W) in A

  // Atomics are reads and writes, not fences
  A in R + W

  // Acquire can be used on atomic reads or fences
  ACQ in ((R & A) + F)

  // Release can be used on atomic writes or fences
  REL in ((W & A) + F)

  // Fences must be release or acquire
  F in (ACQ + REL)

  // Non-Private can be used only for memory accesses
  NONPRIV in R + W

  // Atomic operations are always Non-Private
  A in NONPRIV

  // Availability Semantics requires Release memory order
  // Visibility Semantics requires Acquire memory order
  SEMAV in REL
  SEMVIS in ACQ

  // AVDEVICE and VISDEVICE are special host operations that are not memory
  // accesses or fences; they are distinct operations
  no (AVDEVICE + VISDEVICE) & (R + W + F + CBAR + RFINIT)
  no AVDEVICE & VISDEVICE

  // Same Control Barrier instance is an equivalence relation
  is_equivalence[scbarinst, CBAR]

  // No pair of the same Control Barrier instance can be in the same thread
  no scbarinst & rai[po]

  // Control Barrier instances must have the same Program Order in all threads
  no (scbarinst & (po . scbarinst . po))

  // The same Control Barrier instance must have the same scope and semantics
  no scbarinst & (SCOPEDEV -> (EV - SCOPEDEV))
  no scbarinst & (SCOPEQF -> (EV - SCOPEQF))
  no scbarinst & (SCOPEWG -> (EV - SCOPEWG))
  no scbarinst & (SCOPESG -> (EV - SCOPESG))
  no scbarinst & (ACQ -> (EV - ACQ))
  no scbarinst & (REL -> (EV - REL))
  no scbarinst & (SEMSC0 -> (EV - SEMSC0))
  no scbarinst & (SEMSC1 -> (EV - SEMSC1))
  no scbarinst & (SEMSC2 -> (EV - SEMSC2))

  // Each memory access must have a single storage class
  SC0 + SC1 + SC2 = R + W
  no (SC0 & SC1) + (SC0 & SC2) + (SC1 & SC2)

  // Acquire and Release memory order requires non-empty storage class semantics
  // and vice versa
  ACQ + REL = SEMSC0 + SEMSC1 + SEMSC2

  // Atomics, fences, and control barriers have a single scope
  A + F + CBAR in SCOPESG + SCOPEWG + SCOPEQF + SCOPEDEV
  no SCOPEQF & SCOPEDEV
  no SCOPEWG & SCOPEDEV
  no SCOPESG & SCOPEDEV
  no SCOPEWG & SCOPEQF
  no SCOPESG & SCOPEQF
  no SCOPESG & SCOPEWG

  // Same-Reference accesses have the same storage class
  sref in (SC0 -> SC0) + (SC1 -> SC1) + (SC2 -> SC2)

  // System-Synchronizes-With is acyclic and synchronizes all events in a thread
  no (sthd . ssw) + (ssw . sthd) - ssw
  is_acyclic[ssw]

  // Derived relations

  DV = SCOPEDEV
  QF = DV + SCOPEQF
  WG = QF + SCOPEWG
  SG = WG + SCOPESG

  SC01 = SC0 + SC1
  SC02 = SC0 + SC2
  SC12 = SC1 + SC2
  SC012 = SC01 + SC2

  SEMSC01 = SEMSC0 & SEMSC1
  SEMSC02 = SEMSC0 & SEMSC2
  SEMSC12 = SEMSC1 & SEMSC2
  SEMSC012 = SEMSC01 & SEMSC2

  sc2sem = (SC0 -> SEMSC0) + (SC1 -> SEMSC1) + (SC2 -> SEMSC2)
  sem2sc = (SEMSC0 -> SC0) + (SEMSC1 -> SC1) + (SEMSC2 -> SC2)

  inscope = (DV -> DV) + (sqf & (QF -> QF)) + (swg & (WG -> WG)) + (ssg & (SG -> SG))
  mutordatom = (sref & (A -> A) & inscope) - iden
  rai[asmo] = (W -> W) & mutordatom

  rs = (stor[REL]) . (rc[(stor[F]) . (po & sem2sc)]) . (stor[W & A]) . *((imm[asmo]) . (stor[R & W]))
  swra = rs . (rf & mutordatom) . (rc[(po & sc2sem) . (stor[F])]) . (stor[ACQ])
  swbar = (stor[REL & F]) . (rc[po]) . ((scbarinst & inscope) - iden) . (rc[po]) . (stor[ACQ & F])
  sw = inscope & (swra + swbar)

  ithb0 = ^(ssw +
    (stor[SEMSC0]) . sw . (stor[SEMSC0]) +
    (stor[SC0 + SEMSC0]) . po . (stor[REL & SEMSC0]) +
    (stor[ACQ & SEMSC0]) . po . (stor[SC0 + SEMSC0]))

  ithb1 = ^(ssw +
    (stor[SEMSC1]) . sw . (stor[SEMSC1]) +
    (stor[SC1 + SEMSC1]) . po . (stor[REL & SEMSC1]) +
    (stor[ACQ & SEMSC1]) . po . (stor[SC1 + SEMSC1]))

  ithb2 = ^(ssw +
    (stor[SEMSC2]) . sw . (stor[SEMSC2]) +
    (stor[SC2 + SEMSC2]) . po . (stor[REL & SEMSC2]) +
    (stor[ACQ & SEMSC2]) . po . (stor[SC2 + SEMSC2]))

  ithb01 = ^(ssw +
    (stor[SEMSC01]) . sw . (stor[SEMSC01]) +
    (stor[SC01 + SEMSC01]) . po . (stor[REL & SEMSC01]) +
    (stor[ACQ & SEMSC01]) . po . (stor[SC01 + SEMSC01]))

  ithb02 = ^(ssw +
    (stor[SEMSC02]) . sw . (stor[SEMSC02]) +
    (stor[SC02 + SEMSC02]) . po . (stor[REL & SEMSC02]) +
    (stor[ACQ & SEMSC02]) . po . (stor[SC02 + SEMSC02]))

  ithb12 = ^(ssw +
    (stor[SEMSC12]) . sw . (stor[SEMSC12]) +
    (stor[SC12 + SEMSC12]) . po . (stor[REL & SEMSC12]) +
    (stor[ACQ & SEMSC12]) . po . (stor[SC12 + SEMSC12]))

  ithb012 = ^(ssw +
    (stor[SEMSC012]) . sw . (stor[SEMSC012]) +
    (stor[SC012 + SEMSC012]) . po . (stor[REL & SEMSC012]) +
    (stor[ACQ & SEMSC012]) . po . (stor[SC012 + SEMSC012]))

  hb = po + ithb0 + ithb1 + ithb2 + ithb01 + ithb02 + ithb12 + ithb012

  avvisinc = ((stor[SG]) . sref) + (sref . (stor[SG])) + (sc2sem . (stor[SEMAV])) + ((stor[SEMVIS]) . sem2sc)
  apo = rc[po] & avvisinc
  ahb = hb & avvisinc

  avsg = stor[SG & (W + SEMAV)]
  avwg = (chains & (rc[avsg . (ssg & ahb)])) . (stor[WG & (W + SEMAV)])
  avqf = (chains & (rc[avsg . (ssg & ahb)]) . (rc[avwg . (swg & ahb)])) . (stor[QF & (W + SEMAV)])
  avdv = (chains & (rc[avsg . (ssg & ahb)]) . (rc[avwg . (swg & ahb)]) . (rc[avqf . (sqf & ahb)])) . (stor[DV & (W + SEMAV)])

  vissg = stor[SG & (R + SEMVIS)]
  viswg = (stor[WG & (R + SEMVIS)]) . (chains & (rc[(ssg & ahb) . vissg]))
  visqf = (stor[QF & (R + SEMVIS)]) . (chains & (rc[(swg & ahb) . viswg]) . (rc[(ssg & ahb) . vissg]))
  visdv = (stor[DV & (R + SEMVIS)]) . (chains & (rc[(sqf & ahb) . visqf]) . (rc[(swg & ahb) . viswg]) . (rc[(ssg & ahb) . vissg]))

  locord = sloc & (
    ((stor[R]) . ^ssw . (stor[R + W])) +
    ((stor[W]) . hb . (stor[AVDEVICE]) . hb . (stor[W])) +
    ((stor[W]) . hb . (stor[AVDEVICE]) . hb . (stor[VISDEVICE]) . hb . (stor[R])) +
    ((stor[R & NONPRIV]) . hb . (stor[(R + W) & NONPRIV])) +
    sref & ((hb & sthd) +
      ((stor[W & NONPRIV]) . apo . avsg . (hb & ssg) . (stor[W & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avwg . (hb & swg) . (stor[W & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avqf . (hb & sqf) . (stor[W & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avdv . hb . (stor[W & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avsg . (hb & ssg) . vissg . apo . (stor[R & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avwg . (hb & swg) . viswg . apo . (stor[R & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avqf . (hb & sqf) . visqf . apo . (stor[R & NONPRIV])) +
      ((stor[W & NONPRIV]) . apo . avdv . hb . visdv . apo . (stor[R & NONPRIV]))))

  fr = (~rf . (asmo + ((W -> W) & locord))) + (sloc & (RFINIT -> W)) - iden
  dr = sloc - ((R - W) -> (R - W)) - iden - mutordatom - rai[locord]

  // Visible-To = Location-Ordered Write-to-Read with no intervening Write
  visto = imm[(stor[W]) . locord] . (stor[R])
}

pred consistent[X:Exec] {
  // Relations locord, rf, fr, and asmo must not form cycles
  is_acyclic[X.locord + X.rf + X.fr + X.asmo]

  // Non-atomic access cannot read-from a value that is shadowed by another write
  no (X.rf . (stor[X.R - X.A])) & twoplus[stor[X.W] . (X.locord)]
}

pred racefree[X:Exec] {
  no X.dr
}

pred locordcomplete[X:Exec] {
  // In a race-free program, any reads and writes at the same location must
  // be ordered by locord or mutordatom
  rai[X.locord] + X.mutordatom - ((X.R - X.W) -> (X.R - X.W)) =
    X.sloc - iden - ((X.R - X.W) -> (X.R - X.W))
}

// Asserts that should be true for all executions:

// locord only relates operations at the same location
assert AssertLocordSameLoc { all X : Exec | X.locord in X.sloc }

// locord is acyclic
assert AssertLocordAcyclic { all X : Exec | !consistent[X] || is_acyclic[X.locord] }

// If (consistent && racefree) then locordcomplete
assert AssertLocordComplete1 { all X : Exec | !(racefree[X] && consistent[X]) || locordcomplete[X] }

// If (locordcomplete && consistent) then racefree
assert AssertLocordComplete2 { all X : Exec | !(locordcomplete[X] && consistent[X]) || racefree[X] }

// An event cannot synchronize-with itself
assert AssertNoSwSelf { all X : Exec | !consistent[X] || no ((X.sw) & iden) }

// No (W -> W -> R) in visto
assert AssertVisTo { all X : Exec | no ((X.visto) & ((stor[X.W]) . (X.locord) . (stor[X.W]) . (X.locord) . (stor[X.R]))) }
