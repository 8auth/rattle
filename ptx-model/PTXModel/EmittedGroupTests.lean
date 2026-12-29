-- Copyright 2026 Open Rattle contributors
-- SPDX-License-Identifier: Apache-2.0
module

import PTXModel.EmittedGroup
meta import PTXModel.EmittedGroup

namespace PTXModel.EmittedGroup

private def saved := include_str "../emitted/group.ptx"

/-- Numbers that are unlike each other and use all 32 bits. -/
private def numbers (count : Nat) : Array UInt32 :=
  (Array.range count).map fun i => UInt32.ofNat ((i + 1) * 2654435761 + i * i * 40503)

/-- The turns to try: each instruction by itself, a few, and one thread after the other, from both ends. -/
private def turns : List (Nat × Bool) :=
  [(1, false), (1, true), (3, false), (7, true), (1000, false), (1000, true)]

private def failsWith (result : Except String Result) (start : String) : Bool :=
  match result with
  | .error e => e.startsWith start
  | .ok _ => false

/-! ## `block_sums`: a block adds up its numbers in shared memory, with a barrier before each step -/

private def sums (blocks threads : Nat) (turn : Nat × Bool := (1, false)) : Config :=
  { blocks, threads, shared := 4 * threads, turn := turn.1, backwards := turn.2
    args := #[.u64 4096, .u64 65536]
    buffers := #[⟨4096, numbers (blocks * threads)⟩, ⟨65536, Array.replicate blocks 7⟩] }

private def sumsRight (blocks threads : Nat) (turn : Nat × Bool) : Bool :=
  let given := numbers (blocks * threads)
  let expected := (Array.range blocks).map fun b => (given.extract (b * threads) ((b + 1) * threads)).foldl (· + ·) 0
  match run saved "block_sums" (sums blocks threads turn) with
  | .ok r => r.buffers == #[given, expected]
  | .error _ => false

#guard turns.all fun turn => [1, 2, 4, 16].all fun threads => sumsRight 3 threads turn
#guard sumsRight 2 64 (5, true)

-- Eight threads halve three times: the numbers are written in phase 0 and the sum is read in phase 3.
#guard match run saved "block_sums" (sums 1 8) with
  | .ok r => r.trace.map (·.phase) |>.foldl max 0 |> (· == 3)
  | .error _ => false

private def withoutBarrier := saved.replace "    bar.sync 0;\n" ""

-- Without the barrier a launch is refused, also where the threads ran one after the other and the sum came out right.
#guard turns.all fun turn => [2, 4, 16].all fun threads =>
  failsWith (run withoutBarrier "block_sums" (sums 1 threads turn)) "race at shared offset" ||
  failsWith (run withoutBarrier "block_sums" (sums 1 threads turn)) "shared memory at the offset"
#guard failsWith (run withoutBarrier "block_sums" (sums 1 2 (1000, true))) "race at shared offset"

-- Only the threads that add wait: the others end.
#guard failsWith (run (saved.replace
    "    bar.sync 0;\n    setp.lt.u32 %p1, %r0, %r8;\n    @!%p1 bra L5;\n"
    "    setp.lt.u32 %p1, %r0, %r8;\n    @!%p1 bra L5;\n    bar.sync 0;\n") "block_sums" (sums 1 4))
  "a thread ended while others wait"

#guard failsWith (run saved "block_sums" { sums 1 4 with shared := 12 }) "no shared memory at the offset 12"
#guard failsWith (run (saved.replace "    cvta.shared.u64 %rd2, %rd2;\n" "") "block_sums" (sums 1 4))
  "an offset in shared memory is no address"
#guard failsWith (run (saved.replace "    st.u32 [%rd8], %r6;\n" "") "block_sums" (sums 1 4))
  "shared memory at the offset 0 is read before it is written"
#guard failsWith (run saved "block_sums" { sums 1 4 with steps := 100 }) "step budget exhausted"

/-! ## `atomics_u32`: every thread changes the same six cells -/

private def changes (count : Nat) (turn : Nat × Bool) : Config :=
  let given := numbers count
  { blocks := 3, threads := 4, turn := turn.1, backwards := turn.2
    args := #[.u64 4096, .u64 65536, .u32 (UInt32.ofNat count)]
    buffers := #[⟨4096, given⟩, ⟨65536, Array.replicate 6 given[0]!⟩] }

private def changesRight (count : Nat) (turn : Nat × Bool) : Bool :=
  let given := numbers count
  let all (op : AtomOp) := given.foldl op.apply given[0]!
  match run saved "atomics_u32" (changes count turn) with
  | .ok r => r.buffers == #[given, #[all .add, all .minU, all .maxU, all .and, all .or, all .xor]]
  | .error _ => false

#guard turns.all fun turn => [1, 5, 12].all fun count => changesRight count turn

-- A load and a store are no atomic operation.
#guard turns.all fun turn => failsWith (run (saved.replace "    atom.add.u32 %r7, [%rd1], %r6;\n"
    "    ld.u32 %r7, [%rd1];\n    add.u32 %r7, %r7, %r6;\n    st.u32 [%rd1], %r7;\n") "atomics_u32" (changes 12 turn))
  "race at address 65536"

/-! ## `exchanges_u32`: every thread adds one with compare-and-exchange, and passes a number on with exchange -/

private def exchanges (count : Nat) (turn : Nat × Bool) : Config :=
  { blocks := 3, threads := 4, turn := turn.1, backwards := turn.2
    args := #[.u64 4096, .u64 8192, .u64 65536, .u32 (UInt32.ofNat count)]
    buffers := #[⟨4096, #[0]⟩, ⟨8192, #[0]⟩, ⟨65536, Array.replicate count 99⟩] }

/-- The counter is right, and each number that a thread left was found once or is still there. -/
private def exchangesRight (count : Nat) (turn : Nat × Bool) : Bool :=
  match run saved "exchanges_u32" (exchanges count turn) with
  | .ok r => r.buffers[0]? == some #[UInt32.ofNat count] &&
    match r.buffers[1]?, r.buffers[2]? with
    | some last, some found =>
      ((last ++ found).toList.map (·.toNat)).mergeSort == List.range (count + 1)
    | _, _ => false
  | .error _ => false

#guard turns.all fun turn => [0, 1, 5, 12].all fun count => exchangesRight count turn

private def tries (turn : Nat × Bool) : Nat :=
  match run saved "exchanges_u32" (exchanges 12 turn) with
  | .ok r => (r.trace.filter (·.address == 4096)).size
  | .error _ => 0

-- One thread after the other: the first needs one try and each later one two. Turns of one instruction make them fail.
#guard tries (1000, false) == 23
#guard tries (1, false) > 23

#guard failsWith (run (saved.replace "    atom.exch.b32 %r11, [%rd1], %r10;\n"
    "    ld.u32 %r11, [%rd1];\n    st.u32 [%rd1], %r10;\n") "exchanges_u32" (exchanges 12 (1, false)))
  "race at address 8192"

-- 50,000 equal loads and one store of another thread: found at once, and no race when the phases differ.
private def loads (storePhase : Nat) : Array CtaAccessEvent :=
  (Array.replicate 50000 { threadIdx := 0, space := .global, address := 64, kind := .read, phase := 0 }).push
    { threadIdx := 1, space := .global, address := 64, kind := .write, phase := storePhase }
#guard (race (loads 0)).isSome && (race (loads 1)).isNone
-- 50,000 cells with one load each cost no square either. Of two races, the one whose cell came first is told.
private def cellsOf (count : Nat) (threadIdx : UInt32) (kind : CtaAccessKind) : Array CtaAccessEvent :=
  (Array.range count).map fun i => { threadIdx, space := .global, address := UInt32.ofNat (4 * i), kind, phase := 0 }
#guard (race (cellsOf 50000 0 .read)).isNone
#guard ((race (cellsOf 50000 0 .read ++ (cellsOf 50000 1 .write).extract 700 900)).map (·.1.address)) == some 2800

/-! ## What the reader refuses -/

private def refuses (old new start : String) : Bool :=
  saved.contains old && failsWith (run (saved.replace old new) "block_sums" (sums 1 4)) start

#guard refuses "ld.u32 %r13, [%rd2];" "ld.u32 %r13, %rd2;" "unsupported instruction"
#guard refuses "ld.u32 %r13, [%rd2];" "ld.u32 %r99, [%rd2];" "unsupported instruction"
#guard refuses "ld.u32 %r13, [%rd2];" "ld.u32 %r013, [%rd2];" "unsupported instruction"
#guard refuses "ld.u32 %r13, [%rd2];" "ld.s32 %r13, [%rd2];" "unsupported instruction"
#guard refuses "bar.sync 0;" "bar.sync 16;" "unsupported instruction"
#guard refuses "div.u32 %r8, %r8, 2;" "div.u32 %r8, %r8, 0;" "unsupported instruction"
#guard refuses "[block_sums_param_1]" "[atomics_u32_param_1]" "unsupported instruction"
#guard refuses "[block_sums_param_1]" "[block_sums_param_01]" "unsupported instruction"
#guard refuses ".param .u64 block_sums_param_1" ".param .u32 block_sums_param_1" "wrong parameters"
#guard refuses ".extern .shared .align 16 .b8 rattle_shared[];" "" "no declaration of rattle_shared"
#guard refuses ".target sm_70" ".target sm_60" "unsupported module directives"
#guard refuses "L5:" "L2:" "invalid or duplicate label"
-- An instruction in front of a label is not dropped with it.
#guard refuses "st.u32 [%rd20], %r13;" "st.u32 [%rd20], %r13; Lhidden:" "invalid or duplicate label"
#guard refuses "L5:" "5L:" "invalid or duplicate label"
#guard refuses "bra L5;" "bra L9;" "unsupported instruction"
#guard failsWith (run (saved.replace "atom.add.u32" "atom.cta.add.u32") "atomics_u32" (changes 12 (1, false)))
  "unsupported instruction"
#guard failsWith (run saved "block_sum" (sums 1 4)) "no single entry"

end PTXModel.EmittedGroup
