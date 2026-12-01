# Fitting a 27B model, its drafter, and a conversation into 12 GB

**Author:** Trevor Rosato ([ORCID 0009-0006-5083-3555](https://orcid.org/0009-0006-5083-3555))  
**Published:** 2026-11-05 by [Honorly Research](https://research.honorlyai.com/)  
**Type:** Report · Inference  
**Original:** https://research.honorlyai.com/fitting-a-27b-model-into-12gb/  
**DOI:** [10.5281/zenodo.24137187](https://doi.org/10.5281/zenodo.24137187)  
**PDF:** https://research.honorlyai.com/pdf/fitting-a-27b-model-into-12gb.pdf

Speculative decoding makes large models fast, but it needs memory a small card does not have. Measuring what verification actually costs, and replaying accepted work instead of snapshotting it, cut the memory speculation held in reserve by 41 times and brought a 27-billion-parameter model to 148 tokens per second on an RTX 4070.

This report describes one campaign from our [consumer-GPU research](https://research.honorlyai.com/the-case-for-gaming-cards): serving a compressed dense 27-billion-parameter model, Qwen3.8-27B in EschaLabs’ two-bit Escha-W2 compression,[1](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-escha) on an RTX 4070 with 12 GB of memory, fast enough for interactive use and with room for an actual conversation.

The weights themselves fit. The hard part was everything else that has to share the card with them. We use speculative decoding: a small draft model proposes several tokens ahead, and the large target model checks them all in one pass, keeping the ones it agrees with.[2](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-spec) Done well, the target emits several tokens for the cost of one forward pass. But the drafter needs memory, and so does the bookkeeping that lets the target undo the proposals it rejects. On a 12 GB card, that bookkeeping turned out to be the largest obstacle.

The best configuration reached a warm median of **148.03 tokens per second** on short requests. Getting there took four separate findings.

## Eight projection rows cost about as much as one

Speculative decoding only pays off if checking several proposed tokens is cheap compared to generating them one at a time. Published curves for that trade-off come from other models, other quantizations and other runtimes, so we measured it for this target directly. We captured the target’s 368 projection operations and timed them as the number of positions being verified grew.

*   Total projection time
*   Time per verified position

Total time (ms) against Positions verified in one pass.

Values for each line, shown by Positions verified in one pass and the matching vertical axis.
| Series | Point | Positions verified in one pass | Vertical axis | Value |
| --- | --- | --- | --- | --- |
| Total projection time | 1 | 1 | Total time (ms) | 23.52 |
| Total projection time | 2 | 2 | Total time (ms) | 23.12 |
| Total projection time | 3 | 3 | Total time (ms) | 23.37 |
| Total projection time | 4 | 4 | Total time (ms) | 23.65 |
| Total projection time | 5 | 5 | Total time (ms) | 23.98 |
| Total projection time | 6 | 6 | Total time (ms) | 24.21 |
| Total projection time | 7 | 7 | Total time (ms) | 24.27 |
| Total projection time | 8 | 8 | Total time (ms) | 24.51 |
| Total projection time | 9 | 9 | Total time (ms) | 24.97 |
| Total projection time | 10 | 10 | Total time (ms) | 25.15 |
| Total projection time | 11 | 11 | Total time (ms) | 25.48 |
| Total projection time | 12 | 12 | Total time (ms) | 25.76 |
| Total projection time | 13 | 13 | Total time (ms) | 26.15 |
| Total projection time | 14 | 14 | Total time (ms) | 26.35 |
| Total projection time | 15 | 15 | Total time (ms) | 26.75 |
| Total projection time | 16 | 16 | Total time (ms) | 26.97 |
| Time per verified position | 1 | 1 | Time per position (ms) | 23.52 |
| Time per verified position | 2 | 2 | Time per position (ms) | 11.56 |
| Time per verified position | 3 | 3 | Time per position (ms) | 7.79 |
| Time per verified position | 4 | 4 | Time per position (ms) | 5.91 |
| Time per verified position | 5 | 5 | Time per position (ms) | 4.8 |
| Time per verified position | 6 | 6 | Time per position (ms) | 4.03 |
| Time per verified position | 7 | 7 | Time per position (ms) | 3.47 |
| Time per verified position | 8 | 8 | Time per position (ms) | 3.06 |
| Time per verified position | 9 | 9 | Time per position (ms) | 2.77 |
| Time per verified position | 10 | 10 | Time per position (ms) | 2.51 |
| Time per verified position | 11 | 11 | Time per position (ms) | 2.32 |
| Time per verified position | 12 | 12 | Time per position (ms) | 2.15 |
| Time per verified position | 13 | 13 | Time per position (ms) | 2.01 |
| Time per verified position | 14 | 14 | Time per position (ms) | 1.88 |
| Time per verified position | 15 | 15 | Time per position (ms) | 1.78 |
| Time per verified position | 16 | 16 | Time per position (ms) | 1.69 |

Figure 1

The target’s projection workload, timed with CUDA events. Eight positions take 24.5 ms against 23.5 ms for one, only 4% more, so the projection cost per position falls by almost eight times. The flat curve is what makes wide speculation worth pursuing on this card.

The curve is nearly flat. Eight positions cost about 4% more than one, so the projection work can be spread over many more accepted tokens. That made the next question urgent: if the target can afford to check many tokens, can the rest of the system afford to propose them?

## Replay accepted work instead of snapshotting it

This target is a hybrid. Some of its layers are recurrent: instead of attending over the whole history, they carry a compact running state forward one token at a time. Speculation complicates that. While the target is checking eight proposed tokens, it does not yet know how many it will accept, so it has to be able to return to the state after any of them.

The straightforward approach keeps a full copy of the recurrent state for every proposed position. At eight positions, that reserved **1,174.5 MiB**, about a tenth of the card, before the drafter or a single conversation had any memory at all.

We ported the approach from ReplaySSM:[3](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-replay) keep only the inputs needed to recompute the state updates, and when the target decides how many tokens it accepts, replay just those updates forward from the last committed state. Rejected proposals are simply discarded.

*   Full state per position1,174.5 MiB
*   Replay accepted updates28.6 MiB

Figure 2

Persistent memory reserved for speculation at eight positions, for one request. Replaying accepted updates instead of snapshotting every position cut it by 41 times and returned more than a gigabyte to the card.

The reduction was **41 times**, and the 1.12 GiB it freed is memory that conversations can use instead. Nothing about the target’s weights changed.

The detail that made it work was numerical. Replaying an update is only correct if it reproduces the original exactly, and a different operation order or precision is enough to drift the state, since floating-point results depend on both.[4](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-numerics) We reused the production recurrence kernel for the replay rather than writing a new one, and batched independent layers through it. One bug is worth passing on to anyone doing similar work: writing into a ring buffer through advanced indexing followed by a copy can update a temporary tensor instead of the buffer itself, silently.

## A drafter needs the computation it was trained with

Freeing memory for a drafter only helps if the drafter proposes tokens the target accepts. Our first integration used a DFlash2 drafter[5](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-dflash) in a different numeric format from the target: both use sixteen bits, but one is FP16 and the other BF16, which trade precision for range differently. Running the drafter in the target’s format produced overflows and garbage proposals. Giving it its own precision, with explicit conversions where the two models share embeddings and features, fixed that.

Precision was not the only mismatch. A small checkpoint does not describe the full computation it was trained to perform; the drafter’s feature processing, convolution and attention had to be ported exactly as trained, not approximated with a generic backbone.[6](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-dflash2) With both in place, the target emitted an average of **6.86 tokens per verification pass** on a code-generation prompt, and the integration ran at **100 tokens per second**. A later drafter, Apathy v3, produced the 148 tokens-per-second configuration.

## The workload sets the speed

That 6.86 tokens per pass came from asking for a Fibonacci function, a highly predictable piece of code. Across a broader set of prompts, the picture changed.

*   Fibonacci function6.9 tokens per pass108.8 tokens/s
*   Min-heap implementation3.7 tokens per pass82.1 tokens/s
*   Concurrent queue design3.4 tokens per pass78.7 tokens/s
*   Rate limiter3.4 tokens per pass78.1 tokens/s
*   Why the sky is blue3.0 tokens per pass69.7 tokens/s

Figure 3

The same configuration on five prompts. Throughput follows how many proposals the target accepts, which follows how predictable the text is. Prose explaining physics is harder to guess than boilerplate code.

Speed in speculative decoding is a property of the configuration and the workload together, because the gain depends on how often the target accepts the draft.[2](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-spec) A horizon that looks ideal on a predictable benchmark spends time drafting and reserving memory for tokens the target rejects on harder text. For a tutor, whose output is mostly explanation rather than code, the honest number is closer to the bottom of this chart than the top. We now track acceptance per workload alongside throughput, and choose speculation settings for the text we actually serve.

## Kernels shaped for verification

The last finding concerned attention during verification. The attention kernel for compressed, four-bit caches was written for the common case of generating one token at a time. Verification checks several positions at once over a long history, and the single-token kernel left most of the GPU idle.

We wrote an experimental kernel that splits the long history into parts processed in parallel, reuses small tiles of queries, and merges the partial results. These are established techniques, used for the same reason in Flash-Decoding;[7](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-flashdec) the work was applying them to this cache format and these shapes. On a synthetic case with eight queries over a 12,288-token history, attention time fell from **5.6 ms to 0.97 ms**, 5.8 times faster, and a nineteen-query case ran 2.75 times faster. This kernel is not yet part of the end-to-end numbers above.

## What this campaign changed

The largest gain came from neither the model nor the hardware. It came from how the runtime represented speculative work, and the model’s file size would never have pointed us there. Fitting a capable model on a small card is mostly a memory accounting problem: weights, drafter, recurrent state, conversation caches and scratch space all compete for the same 12 GB, and the biggest wins come from finding the item on that list that is far larger than it needs to be.

## Methods and scope

All measurements come from one RTX 4070 (12 GB) in a Windows/WSL host with a Ryzen 7 7700X and 32 GB of system memory. Serving rates are warm medians over short prompts with 96 generated tokens, computed from local HTTP request wall time. The two drafter configurations are different checkpoints and are reported separately. The projection curve, speculative-storage comparison and attention kernel are component measurements; the workload sweep is one observation per prompt. These results describe serving speed, not answer quality, which we evaluate separately.

The target model and compression come from Qwen and EschaLabs; ReplaySSM and DFlash are upstream research, and syvai supplied the DFlash2 checkpoint variant. The runtime builds on SGLang.[8](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fn-sglang) Our contribution was the serving integration, the state and execution changes, and the measurements.

1.  EschaLabs, [Qwen3.8-27B-Escha-W2](https://huggingface.co/EschaLabs/Qwen3.8-27B-Escha-W2). [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-escha)
    
2.  Yaniv Leviathan, Matan Kalman and Yossi Matias, [“Fast Inference from Transformers via Speculative Decoding”](https://proceedings.mlr.press/v202/leviathan23a.html), ICML 2023. [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-spec) [↩2](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-spec-2)
    
3.  Ze-Wei Liou et al., [“ReplaySSM: Cache SSM Inputs, Not State”](https://arxiv.org/abs/2610.13778), 2026; code at [ReplaySSM](https://github.com/Johnny-Liou/ReplaySSM). [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-replay)
    
4.  PyTorch, [“Numerical accuracy”](https://docs.pytorch.org/docs/2.14/notes/numerical_accuracy.html), PyTorch 2.14 documentation. [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-numerics)
    
5.  [DFlash](https://github.com/z-lab/dflash); syvai, [Qwen3.8-27B-DFlash2-W4A16](https://huggingface.co/syvai/Qwen3.8-27B-DFlash2-W4A16). [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-dflash)
    
6.  Inco AI, [“DFlash 2: Keep Drafting Parallel”](https://inco.ai/blog/dflash2/), 2026. [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-dflash2)
    
7.  Tri Dao, Daniel Haziza, Francisco Massa and Grigory Sizov, [“Flash-Decoding for long-context inference”](https://pytorch.org/blog/flash-decoding/), PyTorch Blog, 2023. [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-flashdec)
    
8.  [SGLang](https://github.com/sgl-project/sglang). [↩](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/#user-content-fnref-sglang)

---

This is a full-text mirror of [Fitting a 27B model, its drafter, and a conversation into 12 GB](https://research.honorlyai.com/fitting-a-27b-model-into-12gb/), by Trevor Rosato, published by Honorly Research. Figures and interactive elements are on the original page. Index of all papers: [github.com/trevor050/research](https://github.com/trevor050/research).
