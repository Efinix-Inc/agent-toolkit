# Changing a FIFO core (`efx_fifo_top`)

## Limits (FIFO Core User Guide)
| Setting | Rule |
|---|---|
| `DEPTH_2` | log2 of the depth: 10 = 1024, 11 = 2048. Depth is 16 to 131072 |
| `DATA_WIDTH` | 1 to 512 |
| `RAM_STYLE` = registers | Only at depth 16. It cannot free block RAM from a 32-word or deeper FIFO |
| `OUTPUT_REG` | 1 adds one clock to `rdata` and `rd_valid_o` |

## Deeper FIFO
1. First ask whether it is needed: read the design's overflow flag on the current build. No overflow means that more depth gains nothing.
2. If `plan` shows that it does not fit, say so and offer the options, smallest change first: keep the old depth; free a named memory; reduce another core's buffer. The last two change things the user did not ask for, so do not do them silently.
3. `datacount_o` gets wider. Check for logic compared against the old depth.

## FWFT to STANDARD: ready-made fix
In FWFT, `rdata` is valid before `rd_en_i`. In STANDARD, it comes one clock after and holds until the next read. Logic such as `valid = rd_valid_o && rd_en` then corrupts data with no build warning. Keep one word fetched ahead instead:

```verilog
reg have;                                               // rdata holds a word not yet accepted
assign rd_en = ~empty && (~have || (valid && ready));   // fetch when free, or being accepted now
assign valid = have;                                    // add the design's own enable here if it has one
always @(posedge clk)
   if (rst) have <= 1'b0;                               // use the design's own reset style
   else     have <= rd_en ? 1'b1 : (valid && ready) ? 1'b0 : have;
```
- `rdata` itself is the holding register: no extra data register, one word per clock, nothing lost when `ready` drops.
- If `valid` includes an enable, `valid && ready` must include it too. Often the old `valid` signal already means "accepted": then use that signal in place of `valid && ready`.
- Leave `rd_valid_o` unconnected, keep `OUTPUT_REG` = 0, and replace status bits that used `empty` to mean "no word waiting" with `~have`.
- STANDARD to FWFT: the reverse. Remove the read-ahead, and take `rdata` in the same clock as `rd_en_i`.

**Already proven, so do not design or simulate this pattern again:** 101,359 words over three random runs with long stalls on the real FIFO RTL (reset synchroniser replaced by a plain one), 0 wrong or missing; the old FWFT logic got almost every word wrong. Spend the checking time on how it is fitted into this design, then on the board.

## Source
[FIFO Core UG](https://www.efinixinc.com/support/docsdl.php?s=ef&pn=FIFO2-CORE), Customizing. Pattern simulated with Icarus Verilog, 2026-12, then used on a Ti60F225 board (50 bits x 1024 camera FIFO): 1,593 frames of 145,800 words, words written = words read, no overflow or underflow.
