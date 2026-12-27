# Emitted vector add

`src/Emitted.antt` interprets the instruction forms in the saved `vector_add.ptx`. The table compares its interpreter with `PTXModel/Emitted.lean` at the base of this branch. Section numbers refer to the [PTX ISA 8.0 manual](https://docs.nvidia.com/cuda/archive/12.0.0/parallel-thread-execution/index.html).

| Form | PTX ISA | Comparison with Lean |
| --- | --- | --- |
| `ldParam64` | 5.1.6, 9.7.8.8 | Same numbered parameter load. The AnTT ABI supplies a natural number and takes its remainder modulo 2⁶⁴. The Lean ABI supplies a `BitVec 64`. |
| `ldParam32` | 5.1.6, 9.7.8.8 | Same numbered parameter load with the corresponding 32-bit representation. |
| `movValues` | 9.7.8.3 | Same tagged local address at byte offset zero. |
| `cvtaLocal` | 9.7.8.17 | Same identity on the tagged representation. It relies on the driver keeping global memory outside the local window. |
| `st64` | 9.7.8.11 | Same store from a numerical wide register into an aligned, wholly contained cell of the lane's `values`. Wrong tags and offsets fail. |
| `ld64` | 9.7.8.8 | Same aligned private-cell load into a numerical wide register. Wrong tags and offsets fail. |
| `add64` | 9.7.1.1 | Same modulo-2⁶⁴ addition for numerical addresses, and offset addition without wrap for tagged local addresses. Both refuse a tagged right operand. |
| `add64Imm` | 9.7.1.1 | Same 64-bit immediate conversion and the same two address addition cases. |
| `mulLo64Imm` | 9.7.1.3 | Same low 64 bits of an unsigned product with a 64-bit immediate. Both refuse a local address as an operand. |
| `cvtU64U32` | 9.7.8.18 | Same zero extension. AnTT copies the natural value of the canonical 32-bit register. Lean uses `setWidth 64`. |
| `movSpecial` | 9.7.8.3, 10.1, 10.2, 10.6 | Same x coordinates and width. AnTT converts them to words on the move. Lean converts them when supplying the environment. |
| `mulLo32` | 9.7.1.3 | Same low 32 bits of an unsigned product, using remainder in AnTT. |
| `add32` | 9.7.1.1 | Same low 32 bits of a sum, using remainder in AnTT. |
| `setpLt32` | 9.7.5.2 | Same unsigned comparison into a predicate register. AnTT compares the natural values of the words. |
| `braUnless` | 9.7.11.2, 9.7.11.3 | Same branch to a numerical instruction position when the predicate is false. |
| `ldF32` | 9.7.8.8 | Same numerical address and continuation, which receives an arbitrary value of float type `F`. Both refuse the local address tag. |
| `addF32` | 9.7.3.3 | AnTT uses the supplied `F → F → F` operation. Lean uses its built-in `Float32` addition. |
| `stF32` | 9.7.8.11 | Same numerical address, float operand and next state. Both refuse the local address tag. |
| `ret` | 9.7.11.6 | Same advance of the counter and halt of the entry thread. Later turns produce no accesses. |

AnTT is parameterized by its float carrier. The original Lean interpreter starts float registers at zero. The new interpreter gets its dummy initial float from the mathematical memory function, without logging a load. The saved code fills each float register before using it. Both initialize other registers and local cells to zero. The three opcodes for SAXPY and the unconditional branch in Lean's wider instruction set are absent from this model.

Local tags abstract away the numeric generic addresses of the driver's local windows. In the saved kernel, all local accesses are the eight-byte spills at byte offsets 0, 8 and 16. The shared turn checks validity and 4-byte alignment for each float access. Both models treat the addressed word as one cell. The AnTT turn also logs the successful global access under the actual flattened thread identity. Its one-row launch uses actual schedule coordinates and treats oversized u32 lengths and block widths as unrepresentable.
