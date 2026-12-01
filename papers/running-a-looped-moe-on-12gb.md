# Running a looped mixture-of-experts model at full quality on 12 GB

**Author:** Trevor Rosato ([ORCID 0009-0006-5083-3555](https://orcid.org/0009-0006-5083-3555))  
**Published:** 2026-11-23 by [Honorly Research](https://research.honorlyai.com/)  
**Type:** Report · Inference  
**Original:** https://research.honorlyai.com/running-a-looped-moe-on-12gb/  
**PDF:** https://research.honorlyai.com/pdf/running-a-looped-moe-on-12gb.pdf

The same weight-reusing loop that makes us uneasy about oversight is what packs unusual capability into a 12 GB gaming card. Placing Inkling 2 Mini's looped experts on the GPU doubles its speed with a stock flag; rebuilding offloading, caching, weight packing and prefill around its three-pass core doubles it again, to 54.2 tokens per second on an RTX 4070 at full quality.

Last month we published [an essay](https://research.honorlyai.com/looped-models-are-burning-the-runway) arguing that looped models are burning the runway interpretability needs. A model that runs the same layers several times per token can do more of its reasoning inside its activations and less of it in text anyone can read, just as chain-of-thought monitoring is already losing ground on its own. We stand by that argument.

This report makes a looped model run twice as fast as the best stock setup on a gaming card, at the same quality.

We do not think those two things conflict, and the dividing line is capability. Thinking Machines’ Inkling 2 Mini[1](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-inkling) is 26.4 billion parameters with 3.4 billion active per token, across 24 layers of 128 routed experts, and its middle twelve layers, 6 through 17, run **three times per token** with shared weights. By the model card’s account, the three passes deliver roughly 5.4 billion effective active parameters per token from weights a desktop PC can hold.[1](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-inkling) That property is what makes a small looped model valuable for cheap serving and what makes a frontier one dangerous. We come back to both at the end; this report is about making the small one run well.

In our earlier [35B mixture-of-experts report](https://research.honorlyai.com/running-a-35b-moe-on-12gb), we bought speed on a 12 GB card by asking each token to consult fewer experts, which traded away answer quality. Here we refused that trade. Stock llama.cpp with every expert in system memory decodes Inkling 2 Mini at **13.7 tokens per second**. Moving the looped layers’ experts onto the GPU, which a stock flag can already do, doubles that to **27.3**. Our exact-tier fork of llama.cpp[2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-llama) doubles it again, to **54.2 tokens per second**, while keeping mean KL divergence at **0.002** against the UD-Q8\_K\_XL reference, the noise floor of floating-point summation order. Cold 15,000-token prompt processing fell from **45 seconds to 14**. The fork, the tools and every measurement in this report are open source.[3](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-repo)

*   Every expert in system memorystock llama.cpp, --n-cpu-moe 2413.7
*   Looped layers' experts on the GPUplacement only, stock build27.3
*   8-bit repack of layers 20 to 23two more layers fit32.3
*   Fused decode kernels39.8
*   Hot-expert cachehits on the GPU, misses on the CPU44.5
*   Lossless 12-bit packingroom for more hot experts50.5
*   GPU sampling, prefetch52.9
*   Fewer launches, tensor coresshipped54.2

Figure 1

Single-stream decode speed, in tokens per second at 16k context, as each change landed. The first bar is stock llama.cpp with every expert in system memory, the second the same stock build with the looped layers’ experts placed on the GPU, and the last the shipped fork. Every step stays within the 0.002 KL-divergence floor that reordering floating-point sums produces; the 8-bit repack of layers 20 to 23 is the only change to the weights themselves (see Methods).

## Loops break standard offloading

When a sparse model does not fit in 12 GB of VRAM, the usual move is to push some layers’ experts out to system RAM. Stock llama.cpp’s `--n-cpu-moe` flag does this starting from layer 0. On an ordinary transformer, every layer runs once per token, so offloading from the front is as good as any other order. On a looped model, it is backwards.

Because Inkling 2 Mini runs layers 6 through 17 three times per token, their experts are read three times as often as the experts in layers 0 to 5 or 18 to 23. With all experts in host memory, the model decoded at **13.7 tokens per second**. Keeping the looped core in VRAM first and moving only the single-pass outer layers to RAM doubled decode to **27.3 tokens per second** with identical weights and no code changes.

Inspecting the GGUF file turned up a second free win. Thinking Machines’ official checkpoint stores the experts in layers 20 to 23 in 8-bit MXFP8, while Unsloth’s UD-Q8\_K\_XL conversion[4](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-unsloth) upcast them to 16-bit BF16, doubling their size without adding information. Re-encoding those eight tensors as 8-bit Q8\_0 is not bit-exact, since Q8\_0 is an integer format and MXFP8 a floating-point one, but the change is far below anything we can measure in use (mean KL divergence 0.00005 on the reference’s own kernels). It shrank the model file from **22.9 GB to 19.0 GB**, freed enough VRAM to pull layers 18 and 19 onto the GPU, and lifted decode to **32.3 tokens per second**.

## Hot experts on the GPU, cold ones on the CPU

After fusing small decode kernels (**39.8 tokens per second**), the GPU spent most of each token waiting on the CPU to compute experts for the remaining offloaded layers.

Tracing expert routing across 20 prompts showed why static placement leaves speed behind. Across a wide mix of prompts, expert usage looks fairly spread out, so a fixed subset in VRAM covers only about half of what gets called. Inside a single conversation, the model settles into a much narrower neighborhood: in the late layers, the top quarter of experts cover **75 to 89%** of routings.

We reserved VRAM for a cache of roughly **270 hot experts** from the offloaded layers, seeded from held-out routing traces so benchmark prompts never leak into the set. On each token, the GPU computes the selected experts it holds while the CPU computes the misses at the same time, and the two partial sums are added. As a conversation shifts topics, an adaptive controller streams newly hot experts into VRAM in the background without stalling decode. That cache absorbs about **60%** of the CPU layers’ expert work and lifted decode from **39.8 to 44.5 tokens per second**.

## Recovering wasted bits without losing precision

Just as in our [dense 27B campaign](https://research.honorlyai.com/fitting-a-27b-model-into-12gb), fitting a capable model onto 12 GB quickly turns into a memory-accounting problem. On Windows, crossing roughly **11.9 GB** triggers silent spillover into shared system memory and cuts throughput by about a quarter. To buy both memory bandwidth and room for more hot experts without degrading the weights, we looked at the BF16 attention projections and the output head streamed on every token.

A 16-bit BF16 weight spends half its bits on an exponent and half on the sign and mantissa. The fine digits look like noise and cannot be compressed, but across any block of 256 weights the exponents barely vary. We built a fixed-rate format called **BF12** (**12.25 bits per weight**) that stores one base exponent per block, the raw sign and mantissa bytes, a 4-bit offset for each weight’s exponent, and three inline escape slots for rare outliers. Every weight unpacks bit-for-bit back to its exact BF16 value. A block with more than three outliers would keep its whole tensor in BF16; none of this model’s blocks needed a fourth.

BF12 shrank those tensors by nearly a quarter, sped up their memory-bound reads, and freed **495 MiB** of VRAM for a larger hot-expert set, jumping decode from **44.5 to 50.5 tokens per second**. Synchronization fixes, GPU sampling, L2 prefetch, launch reductions, and an NVFP4 tensor-core kernel adapted from `maya-inkling-mini`[5](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-maya) finished the climb to **54.2 tokens per second**.

## Prefill through a loop

Fast decode does not fix reading a long prompt. Standard prefill pushes a 512-token chunk through all 48 layer applications, then repeats for the next chunk. With roughly 8.5 GB of offloaded experts sitting in system RAM, every chunk re-uploads those experts over PCIe, leaving a cold 15,000-token prompt at **45.4 seconds**.

The fix is layer-major prefill: run one offloaded layer across every chunk of the prompt before moving on, so each expert crosses PCIe once per prompt instead of once per chunk. Loops complicate that schedule, which is why `maya-inkling-mini`’s own layer-major pass is disabled for looped models (`c.n_pass == 1`) and falls back to per-chunk uploads on Inkling 2 Mini.

Our pass cuts only at layer boundaries outside the loop. The outer offloaded layers run layer-major across the whole prompt, while the GPU-resident looped core stays chunk-by-chunk. Instead of allocating a separate VRAM buffer for the temporary expert slab, the pass borrows the idle hot-expert cache bank during the prompt and restores the cached experts afterward (splitting the largest layers in half at 60k context so a smaller hot set still fits). Outputs and KV caches are bit-identical to standard prefill, peak VRAM is lower, and a cold 15,000-token prompt drops from **45.4 seconds to 14.0 seconds**.

This gain is partly a property of our machine. The card sat in a PCIe Gen4 x4 slot wired through the chipset, which makes every expert upload slow, and that is exactly the cost layer-major prefill removes. In a CPU-connected x16 slot we estimate standard prefill would reach roughly 730 to 980 tokens per second and ours about 1,150 to 1,220: still ahead, but by 1.2 to 1.6 times rather than three.

## Short turns without uploading experts

Layer-major prefill has one catch in real conversations. Most follow-up turns are 100- to 400-token tool outputs appended to cached history, not 15,000-token cold files. At 32k context, running layer-major on a single chunk still uploaded every offloaded layer whole and restored the cache bank, taking **2.28 seconds** for 129 new tokens.

Layer-major from one ubatch versus Hot-cache split for 3 tasks.

Layer-major from one ubatch versus Hot-cache split for 3 tasks.

Values for Layer-major from one ubatch, Hot-cache split in seconds.
| Task | Layer-major from one ubatch | Hot-cache split | Notes |
| --- | --- | --- | --- |
| 129 new tokens | 2.28 | 0.88 | — |
| 329 new tokens | 2.47 | 1.63 | — |
| 528 new tokens | 2.62 | 2.21 | — |

Figure 2

Time to process a short follow-up turn appended to 24,000 tokens of cached history at 32k context, median of paired runs. Turns over 512 tokens still take layer-major prefill; the 528-token turn also got faster, and turns of 828 tokens or more were unchanged (within 0.01 seconds).

We split the policy: prompts spanning two or more chunks stay layer-major, while a lone chunk of up to 512 tokens runs through the hot-expert cache split (hits on the GPU, misses on the CPU, nothing uploaded). One safeguard was essential: prompt batches larger than 32 tokens are blocked from updating the adaptive cache, because letting a 300-token tool output vote as 300 recent tokens dragged the hot set toward prompt routing and dropped subsequent decode from 48 to 32 tokens per second. With that cap in place, a 129-token turn fell from **2.28 seconds to 0.88 seconds**, and a 329-token turn fell from **2.47 seconds to 1.63 seconds**, at the same peak VRAM.

## Does it hold up inside a real agent?

As our [long-conversation report](https://research.honorlyai.com/a-speedup-that-only-appears-in-long-conversations) showed, short-prompt numbers do not tell you what happens deep in a real session. To test whether these gains survive a full multi-turn workload, we put each engine behind the Pi coding agent[6](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-pi) on a feature task in `jmespath.py`[7](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-jmespath) (optional function arguments and six new built-ins, checked by 96 hidden tests) at 61,440 tokens of context. Snapshotting the workspace after every tool call let us find the exact wall-clock time to the first passing solution.

Our exact-tier fork solved 3 of 3 runs in a median **10.8 minutes**, against **26.4 minutes** for stock llama.cpp on typical flags (**2.46x** faster, 2 of 3 solved), **17.7 minutes** for stock llama.cpp with loop-aware placement (**1.64x**, 2 of 2), and **15.5 minutes** for tuned stock on the lossy UD-Q4\_K\_XL file (**1.44x**, 2 of 2).

*   Generating tokens
*   Reading the prompt
*   Tools and harness

Our engineofficial weights, exact

10.8 min3 of 3 solved

Stock llama.cpp, tuned4-bit quantized weights

15.5 min2 of 2 solved

Stock llama.cpp, tunedofficial weights

17.7 min2 of 2 solved

Stock llama.cpp, typical settingsofficial weights

26.4 min2 of 3 solved

Strata SQ-20KLD 0.0041

87.7 min1 of 2 solved

Strata SQ-10lossy, KLD 0.060

not solved0 of 2 runs

0102030

Median minutes to a working solution

Median min to a working solution and mean share of each component.
| Engine | Solved | Median min | Generating | Prompt | Tools and harness |
| --- | --- | --- | --- | --- | --- |
| Our engine, official weights, exact | 3 of 3 | 10.8 | 93% | 6% | 1% |
| Stock llama.cpp, tuned, 4-bit quantized weights | 2 of 2 | 15.5 | 87% | 12% | 1% |
| Stock llama.cpp, tuned, official weights | 2 of 2 | 17.7 | 85% | 14% | 1% |
| Stock llama.cpp, typical settings, official weights | 2 of 3 | 26.4 | 86% | 13% | 1% |
| Strata SQ-20, KLD 0.0041 | 1 of 2 | 87.7 | 73% | 27% | 0% |
| Strata SQ-10, lossy, KLD 0.060 | 0 of 2 | not solved |  |  |  |

Figure 3

Median time for the Pi coding agent to reach a workspace that passes all 96 hidden tests, per engine, at 61,440 tokens of context. Each bar is split by the average share of time spent generating tokens, reading prompts, and running tools. Strata SQ-20’s bar is cut off at 30 minutes. With two or three runs per engine, the time differences are well separated but the solve counts are not statistically distinguishable.

Three observations from those runs stood out:

*   **Decode is about 90% of agent time.** Across every llama.cpp arm, generating tokens took **85 to 93%** of time to solution, prefill took 6 to 14%, and tools plus harness stayed under 1%.
*   **The agent never stopped on its own.** Every successful run kept reading files, re-running tests, and re-planning after its workspace already passed all 96 hidden tests until it hit the context cap (or, once, the two-hour wall cap), spending **26 to 31%** of total wall time after the task was solved.
*   **Strata drops the model’s reasoning.** Strata’s server[8](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-strata) discards each turn’s reasoning instead of returning it, so it never reaches the next turn. Current reasoning models aren’t built for that: DeepSeek V4.1 Flash, Kimi K3.1, GLM-5.3, and Qwen3.8-27B all keep earlier reasoning in context while they work through tool calls.[9](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-keep) In an agent loop, that breaks the model. Strata’s SQ-10 pack posted the highest decode rate in the study and solved **0 of 2** runs, and its SQ-20 pack, which drops the reasoning too, solved **1 of 2** in **87.7 minutes**. Stripping the same reasoning on our own engine solved **0 of 3**. That is consistent with the missing reasoning, rather than Strata’s kernels, being the cause; with two or three runs per engine it is a strong hint, not a proof. A fix has been proposed upstream but had not been merged at the time of writing.[10](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-strataissues)

## Where we stand

On the hardware side, this is what [the case for gaming cards](https://research.honorlyai.com/the-case-for-gaming-cards) looks like once you build it. Looped mixture-of-experts models break defaults written for flat transformers: placement has to follow pass count, prefill has to respect the loop boundary, and fitting into 12 GB at full quality means recovering every wasted byte, from upcast GGUF tensors to BF16 exponents. Once those pieces line up, a 12 GB card runs a capable looped 26B model at full quality, and inside a real coding agent reaches a working solution 1.6 times faster than the best stock setup.

For our consumer-GPU research, computation without new weights is the most valuable property a model can have. Serving intelligence cheaply enough that no student has to ration it is increasingly a memory problem, and memory is getting more expensive and harder to buy: in January 2026, TrendForce forecast conventional DRAM contract prices rising 55 to 60% in a single quarter, and server DRAM more than 60%, as suppliers shifted capacity toward HBM for datacenter accelerators.[11](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-dram) A model that thinks harder with the weights it already stores is a direct counterweight to that trend. If looping spreads at the small and mid-sized end of the market, it can pull serving costs down across the industry, not only on our own cards. Until recently, the open looped models we discussed in our essay, Loopie among them, were small research experiments. Inkling 2 Mini is the first open model we know of that makes the practical case.

What worries us is the same mechanism at frontier scale. Our essay was never an argument against a 26-billion-parameter model doing more with less. It was an argument against frontier models, already capable enough to shape what their chain of thought shows, gaining the ability to move that reasoning off the page. In OpenAI’s measurements, chain-of-thought controllability climbed from 1.7% to 60.9% across three generations without anyone training for it.[12](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-cot) Below some capability threshold, a model cannot exploit extra depth that way, and Inkling 2 Mini sits well below it. Thinking Machines studied looping and monitorability directly and reports in the model card that Inkling 2 Mini “has very little controllability over its chain of thought, and was unable to perform covert side tasks in realistic agentic environments.”[1](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-inkling) Neel Nanda found the same across 34 open-weight reasoning models: “Most models are near zero: 13 of 34 never follow a single instruction.”[13](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-nanda) The frontier looped model is the one we argued against, and we still do. The same loop that makes a small model cheap to serve makes a frontier model harder to watch; which one you get depends on how capable the model already is.

This model also bears directly on our [earlier essay](https://research.honorlyai.com/looped-models-are-burning-the-runway). Thinking Machines did what that essay asked labs to do: it treated recurrent depth as a monitorability decision, measured the model’s control over its reasoning and its ability to carry out covert side tasks, and published both in the model card.[1](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-inkling) That is the standard every looped release, at any scale, should meet.

A careful reader of that essay will ask whether making an open looped model easy to run hastens the release it warned about. We don’t think the path to a frontier looped model runs through a gaming card: the labs able to train one don’t need a 12 GB inference fork, and nothing here makes a model more capable, only cheaper to run at the capability it already has. What a fast, exact build of a small looped model does change is who can study one.

The harder form of that question is legitimization: a thriving ecosystem of small looped models is itself evidence that looping works, and evidence makes the technique more attractive at the frontier. We take that seriously. We don’t think it is answered by withholding engineering from small models, because Thinking Machines published the evidence when it released the model, and frontier labs have results of their own. What open work on small loops can add is what that evidence usually lacks: measurements of what looping does to oversight, made while the models are still small enough to check.

None of that makes the frontier case safer. The threshold that matters is capability, and capability is what scale and better training buy. Small and mid-sized looped models are where this technology delivers the most upside for the least risk, pulling memory requirements and serving costs down where they matter most. They are also where interpretability research on loops can happen now, cheaply, on hardware anyone owns, while the gap between what a model computes and what it writes is still small enough to measure. Making one run well on a gaming card is part of that work. We want looping in every small model that can use it, and kept away from the frontier until we can see inside it.

## Methods and scope

All measurements ran on one desktop PC: RTX 4070 (12 GB), Ryzen 7 7700X, 32 GB DDR5-6000, Windows 11.

**Optimization details and secondary figures.** Re-encoding layers 20 to 23 from BF16 to Q8\_0 gave a prefill KLD of 0.00005 against UD-Q8\_K\_XL. Global top-32 expert coverage across the 20 traced prompts was 46 to 59% vs 75 to 89% within a single prompt in the late layers. BF12 covers 145 BF16 tensors (attention projections plus the 926 MB output head; sign+mantissa entropy 7.97 bits, exponent entropy 2.56 bits) and sped up their batch-1 GEMVs by 1.23 to 1.30x. Cold 15,000-token prefill moved from 330 tok/s (45.4 s) to 1,068 tok/s (14.0 s); at 60k context, splitting each 1,033 MiB Q8\_0 layer into gate/up and down halves keeps the slab at 689 MiB inside a 700 MiB hot-expert bank.

**What “exact” means here.** Changing nothing but the order in which floating-point sums are added moves this model’s output distribution by a mean KL divergence of about 0.002. Running the stock build with only the batch size changed, which sends the same weights through different attention kernels, gives 0.0017 to 0.0027 against the UD-Q8\_K\_XL reference, and repeating an identical configuration gives exactly zero. Every decode change in this report lands in that band. Measured on the reference’s own kernels, where only weight changes show, the shipped build differs by 0.00005, the size of the layer 20 to 23 repack alone. On the same teacher-forced test used for Strata, our build measured 0.0023, Strata’s SQ-20 pack 0.0041 (about twice the floor) and SQ-10 0.060.

**PCIe Gen4 x4 chipset slot.** The RTX 4070 sat in the motherboard’s chipset-connected PCIe Gen4 x4 slot (6.41 GB/s pinned H2D) rather than the CPU-connected x16 slot. From byte-level transfer accounting and archived Nsight Systems traces, we project that a standard Gen4 x16 slot would cut wall time on a six-turn agent task by about **11 to 12%** (5.6 s at 32k, 9.0 s at 60k), mostly from faster prompt processing (cold prefill +40% at 4k, +12 to 22% at 15k to 48k), with steady decode essentially unchanged (+1 to 2%). These x16 figures are projections; the card stayed in the x4 slot.

**Agent benchmark scope and limits.** The agent grid contains 17 counted runs across seven arms (2 to 3 runs per arm, seeds 101 to 103), including a control arm that ran our engine with earlier turns’ `reasoning_content` stripped by a proxy, all on one custom task (`jmespath.py` at `2812594e`, 992 pristine tests plus 96 hidden tests) using Pi 1.6.0 at 61,440 context, 150-turn cap, 2-hour wall cap, and 16,384-token per-response cap. On our arm, a mean 652-second solve spent 607 s decoding (93%), 39 s prefilling (6%), 5 s in tools, and 2 s in other server overhead; seed 101 first passed at 10.8 minutes and ended on the context cap at 14.6 minutes. Strata SQ-10 (KLD 0.060 vs UD-Q8\_K\_XL) re-prefilled 245,000 new prompt tokens per run and SQ-20 (KLD 0.0041) re-prefilled 755,000, against 23,000 to 31,000 on llama.cpp. Time-to-solution ratios between solving arms are well separated, while success rates are not statistically distinguishable at this sample size (Fisher exact p >= 0.1 for every arm against ours); the equal-quality claim rests on teacher-forced KL-divergence gates against UD-Q8\_K\_XL, not on agent pass rates.

**Sampling and tool grammar.** Every agent arm used temperature **0.6** (top-p 0.95, top-k 64, min-p 0) instead of Thinking Machines’ official temperature 1.0, for run-to-run consistency and to match Strata’s top-k 64 sampler; repetition loops appeared in 1 of 17 runs (one stock llama.cpp run on typical settings). `reasoning_effort` was `"none"` on all arms because Strata’s Inkling dialect forces it (the model still thinks up to 10,000 to 16,000 tokens on hard turns). Strata’s users report that on this model “none” produces longer thinking than “low”,[10](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-strataissues) so the absolute task times here are probably pessimistic for every arm; the comparison between engines holds because every arm ran at the same setting. On our llama.cpp arm, GPU sampling (`-bs`, ~2% decode) was automatically disabled by `llama-server` on every agent request because tool definitions attach a lazy grammar.

**Head-to-head comparisons and credits.** In a separate 16k head-to-head on UD-Q4\_K\_XL, `maya-inkling-mini`[5](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-maya) decoded at 25.3 to 38.2 tok/s and prefilled 15k prompts at 206 tok/s on this 12 GB card, against 53.0 to 59.9 decode and 1,023 prefill for our hot-cache recipe on the same weights: its fastest paths need every expert resident in VRAM (a 24 GB card), and its layer-major prefill is disabled for looped models. Inkling 2 Mini is by Thinking Machines.[1](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-inkling) Our fork builds on `ggml-org/llama.cpp`[2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-llama) and Unsloth’s Inkling 2 GGUF and fork,[4](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-unsloth) adapts NVFP4 register decode and launch-batching patterns from `maya-inkling-mini`,[5](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-maya) and compares against Strata (`strata-inkling` 0.1.65).[8](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fn-strata)

1.  Thinking Machines, [Inkling 2 Mini model card](https://huggingface.co/thinkingmachines/Inkling-2-Mini). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-inkling) [↩2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-inkling-2) [↩3](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-inkling-3) [↩4](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-inkling-4) [↩5](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-inkling-5)
    
2.  [llama.cpp](https://github.com/ggml-org/llama.cpp). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-llama) [↩2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-llama-2)
    
3.  [inkling-tps](https://github.com/trevor050/inkling-tps): the engine as a patch series over llama.cpp with a script that reproduces the exact source tree, the serving, benchmark, quality and repack tools, the agent benchmark harness, and the measured results. [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-repo)
    
4.  Unsloth, [Inkling-2-Mini-GGUF](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF) and [unslothai/llama.cpp](https://github.com/unslothai/llama.cpp) (`b12588-mix-c0c3de8`). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-unsloth) [↩2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-unsloth-2)
    
5.  alesha-pro, [maya-inkling-mini](https://github.com/alesha-pro/maya-inkling-mini) (MIT), built on mw00’s [Project Maya](https://github.com/mw00/project-maya). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-maya) [↩2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-maya-2) [↩3](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-maya-3)
    
6.  Badlogic, [Pi coding agent (`pi-mono`)](https://github.com/badlogic/pi-mono), `@earendil-works/pi-coding-agent` 1.6.0. [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-pi)
    
7.  [jmespath.py](https://github.com/jmespath/jmespath.py), commit `2812594e69d43098ef60f81f4efc404c071b0418`. [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-jmespath)
    
8.  Niko1221, [Strata](https://github.com/Niko1221/Strata) (v0.2.19, `strata-inkling` 0.1.65) and [Inkling-2-Mini-Strata packs](https://huggingface.co/strata-engine/Inkling-2-Mini-Strata). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-strata) [↩2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-strata-2)
    
9.  DeepSeek, [Thinking mode](https://api-docs.deepseek.com/guides/thinking_mode) (reasoning must be passed back on every request that carries tools); Moonshot AI, [Thinking models](https://platform.kimi.ai/docs/guide/use-thinking-models) and the [Kimi-K3.1-Pro model card](https://huggingface.co/moonshotai/Kimi-K3.1-Pro); Z.ai, [Thinking mode](https://docs.z.ai/guides/capabilities/thinking-mode) (interleaved and preserved thinking for GLM-5.3); Qwen, [Qwen3.8-27B model card](https://huggingface.co/Qwen/Qwen3.8-27B) (`preserve_thinking` on by default). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-keep)
    
10.  Strata issues [#6612](https://github.com/Niko1221/Strata/issues/6612) (thinking discarded; effort “none” thinks longer than “low”) and [#6733](https://github.com/Niko1221/Strata/issues/6733) (no prompt reuse on requests with tools), with fixes proposed in [#6774](https://github.com/Niko1221/Strata/pull/6774) and [#6869](https://github.com/Niko1221/Strata/pull/6869). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-strataissues) [↩2](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-strataissues-2)
     
11.  TrendForce, [“Conventional DRAM Contract Prices Projected to Rise 55-60% QoQ in 1Q26 as HBM and Server Demand Absorb Capacity”](https://www.trendforce.com/presscenter/news/20260105-12860.html), January 5, 2026. [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-dram)
     
12.  OpenAI, [“GPT-6 Astra System Card”](https://deploymentsafety.openai.com/gpt-6-astra), September 3, 2026, §9.2.1 (GPT-5.5 Thinking 1.7%, GPT-5.6 Sol 16.1%, GPT-6 Astra 60.9% on CoT-Control at 750 to 1,250 reasoning tokens). [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-cot)
     
13.  Neel Nanda, [“Astra can do a concerning amount with no chain of thought”](https://www.alignmentforum.org/posts/eRmzz8J8Qkzqvzrgg/astra-can-do-a-concerning-amount-with-no-chain-of-thought), Alignment Forum, September 10, 2026, appendix on no-CoT reasoning vs controllability across 34 open-weight models. [↩](https://research.honorlyai.com/running-a-looped-moe-on-12gb/#user-content-fnref-nanda)

---

This is a full-text mirror of [Running a looped mixture-of-experts model at full quality on 12 GB](https://research.honorlyai.com/running-a-looped-moe-on-12gb/), by Trevor Rosato, published by Honorly Research. Figures and interactive elements are on the original page. Index of all papers: [github.com/trevor050/research](https://github.com/trevor050/research).
