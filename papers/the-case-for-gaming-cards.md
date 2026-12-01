# The case for gaming cards

**Author:** Trevor Rosato ([ORCID 0009-0006-5083-3555](https://orcid.org/0009-0006-5083-3555))  
**Published:** 2026-11-17 by [Honorly Research](https://research.honorlyai.com/)  
**Type:** Essay · Inference  
**Original:** https://research.honorlyai.com/the-case-for-gaming-cards/

Datacenter accelerators have become extraordinarily expensive, and every dollar of hardware is eventually paid back by the people using the service. We are investigating whether capable models can be served from fleets of mid-range consumer GPUs instead, so that a student's subscription pays for tutoring rather than for depreciation.

Every token a tutor generates runs on a physical chip, and somebody paid for that chip. When a company buys hardware to serve AI, that purchase has to be recovered from the people who use the service, through their subscription or their school’s contract, over the few years before the hardware is obsolete. The more expensive the chip, the more of every student’s price goes to paying it off.

That is why the price of datacenter accelerators matters to us as much as any model benchmark. In October 2026, an 80 GB H100 PCIe card listed at $32,200. A 16 GB GeForce RTX 5070 Ti, a mid-range gaming card, was $1,250 at a major retailer.

Neither number is a bargain. The 5070 Ti was selling well above its launch price. But the gap between them is the gap that this research program exists to exploit. If a model capable enough to tutor well can run on cards like that one, we can serve students without passing on the cost of the most expensive computers in the world.

## What a dollar of hardware buys

For serving language models, two properties of a GPU matter most. Memory decides what fits: the model’s weights, plus room for each conversation’s context. Memory bandwidth often decides how fast it goes: at small batch sizes, decoding is typically memory-bound, because generating each new token means reading the model’s weights out of memory again.[1](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fn-decode)

On both measures, per dollar spent, the consumer mid-range is in a different league.

### GPU memory per $1,000

*   GeForce RTX 5070 Ti16 GB · $1,25012.8 GB
*   GeForce RTX 409024 GB · $2,9998.0 GB
*   RTX PRO 6000 Blackwell96 GB · $16,0006.0 GB
*   H200 NVL141 GB · $36,0003.9 GB
*   H100 PCIe80 GB · $32,2002.5 GB

### Memory bandwidth per $1,000

*   GeForce RTX 5070 Ti717 GB/s
*   GeForce RTX 4090336 GB/s
*   RTX PRO 6000 Blackwell112 GB/s
*   H200 NVL133 GB/s
*   H100 PCIe62 GB/s

Figure 1

Listed prices from the dated sources in the methods table, with manufacturer specifications.[2](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fn-specs) Per dollar, the 5070 Ti buys about five times the memory and eleven times the memory bandwidth of an H100 PCIe. Datacenter prices are single-card listings; some are only available in lots of twenty.

The datacenter cards are not overpriced for what they are. They have far more compute, faster interconnects between cards, much larger memory in a single pool, and they are built to run flat out for years. For training frontier models, or serving models too large to fit anywhere else, there is no substitute. The question is whether a tutor needs any of that.

## Many small replicas

A tutoring service does not need one enormous model answering one enormous request. It needs a capable model answering many ordinary requests at once: thousands of students, each in their own conversation. That workload can be split across many independent copies of the model, one per card, with each card serving its own set of conversations.

Seen that way, a fleet of small cards has an advantage that the per-dollar numbers understate. Each card brings its own memory bandwidth, and the bandwidth of independent cards adds up.

Consider a model that occupies 9 GB, with each conversation needing about a quarter of a gigabyte of working memory at a typical context length. Generating one token for every active conversation means reading the weights once plus each conversation’s working memory once, so a simple ceiling on output speed is the card’s bandwidth divided by the bytes read per step, multiplied by the number of conversations. The weight read is shared by every active conversation, while each conversation’s cache is its own.[1](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fn-decode)

*   12 × RTX 5070 Ti300 conversations, about $15,000~17,600 tokens/s
*   1 × RTX PRO 6000 Max-Q300 conversations~6,400 tokens/s
*   1 × RTX 5070 Ti25 conversations~1,470 tokens/s

Figure 2

A calculated bandwidth ceiling, not a benchmark: a 9 GB model, 0.25 GB of working memory per conversation, and each card’s published bandwidth. Twelve consumer cards hold the same 300 conversations as one 96 GB workstation card, and their combined bandwidth sets a ceiling nearly three times higher.

Real systems fall short of ceilings like these. Compute limits, prompt processing, scheduling, and how full the cards actually are all take their share, and scheduling in particular trades throughput against latency.[3](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fn-sarathi) A fleet also has costs a single card does not: more host machines, more power, more things to break. Those are the costs we are working to measure. But the starting position is striking. For this workload, the cheaper hardware is not just cheaper per gigabyte. Arranged as a fleet, it can be faster.

## The catch is fitting the model

All of this depends on one condition. The model has to fit on the card with room left over for real conversations, and it has to be good enough that students get the same quality of help they would get anywhere else. A fast model that teaches badly is worth nothing to us.

Until recently, that condition ruled the idea out for us. The models small enough for a consumer card were not ones we would trust to tutor. That has changed quickly, for two reasons.

The first is that open-weight models at the 27 to 35 billion parameter scale have become genuinely capable. The second is compression. Modern quantization stores each weight in a handful of bits instead of sixteen, and the best methods now lose surprisingly little doing it.[4](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fn-awq)

*   Qwen3.8-27B, full precisionaverage of 14 benchmarks: 86.3254.0 GB
*   Ternary Bonsai 2 27Baverage of 14 benchmarks: 84.785.95 GB

Figure 3

Weight sizes for the same 27-billion-parameter model at full precision and as a published ternary compression, with the publisher’s averages across fourteen reasoning benchmarks.[5](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fn-bonsai) The compressed model keeps about 98% of the benchmark score in about a ninth of the memory.

A model that once needed a datacenter card now fits, with room to spare, on a card from a gaming PC. What remains is a set of engineering problems that do not show up in a benchmark table. Weights are only part of what has to fit: speculative decoding needs a draft model, every conversation needs its working memory, and the runtime needs scratch space of its own. And fitting is not the same as running fast.

## What we have been able to do on a 12 GB card

We have been working on those problems on an RTX 4070, a card with 12 GB of memory, which is less than the 5070 Ti we would deploy. The tighter budget is deliberate. Anything that fits in 12 GB fits comfortably in 16.

Three results so far, each written up in detail:

**A dense 27B model at up to 148 tokens per second.** Getting a 27-billion-parameter model and its speculative draft model onto one card required rethinking how the runtime stores speculative work. One change cut the memory that speculation held in reserve by 41 times, recovering more than a gigabyte for conversation context. [Read the report.](https://research.honorlyai.com/fitting-a-27b-model-into-12gb)

**A 35B mixture-of-experts model at over 110 tokens per second.** A model that uses only a fraction of its parameters per token is a natural fit for small cards, if you control where its experts live and how many of them each token consults. [Read the report.](https://research.honorlyai.com/running-a-35b-moe-on-12gb)

**A speedup that only appears in long conversations.** A narrow change to how one operation is dispatched improved generation speed in all four paired trials, by a geometric mean of 9.5%, once a conversation had 46,000 tokens of history, while barely registering on short prompts. [Read the report.](https://research.honorlyai.com/a-speedup-that-only-appears-in-long-conversations)

Each of these is a component. None of them is a production fleet. But together they make the central question concrete: capable models do fit on consumer hardware, and they run fast enough for interactive tutoring.

## Control over the whole stack

There is a second reason we care about running our own inference, apart from cost. When a model runs on hardware we operate, we decide exactly what happens to every request: what is logged, what is retained, and who can see it. Student conversations are some of the most sensitive data a school produces. Owning the machine they are processed on gives us more room to build privacy protections into the stack itself, rather than relying on a provider’s policy.

## What we are working on next

The open questions are the ones that decide whether this becomes how we serve students. How do these configurations perform on Honorly’s actual tasks, scored for teaching quality rather than on public benchmarks? What does a fleet deliver in tokens per dollar once real traffic, power, host machines and idle time are counted? Which tasks belong on local models, and which still need the largest models available?

We will publish what we find. Our commitment on the outcome is simple. Every dollar this saves goes back to students, as lower prices and more generous usage. The point of cheap inference is a tutor that nobody has to ration.

## Methods and scope

Prices are asking prices, not transactions, and they change quickly. Each is dated and sourced below; the first four are single-unit figures, and the H200 NVL listing is a tiered offer with a minimum order. Memory and bandwidth figures in Figure 1 are manufacturer specifications.

| Card | Price | Observed | Type | Source |
| --- | --- | --- | --- | --- |
| GeForce RTX 5070 Ti 16 GB | $1,249.99 | Oct 20, 2026 | Retailer listing, checked directly | [Best Buy](https://www.bestbuy.com/product/msi-nvidia-geforce-rtx-5070-ti-16g-gaming-trio-oc-16gb-gddr7-pci-express-gen-5-graphics-card-black/J3P7TXRPQX/sku/6631085) |
| GeForce RTX 4090 | $2,998.82 | Oct 19, 2026 | Median of new listings | [GPU Economy](https://gpueconomy.com/gpu/rtx-4090) |
| RTX PRO 6000 Blackwell | $16,000 | Oct 20, 2026 | Manufacturer marketplace, out of stock | [NVIDIA Marketplace](https://marketplace.nvidia.com/en-us/enterprise/laptops-workstations/nvidia-rtx-pro-6000-blackwell-workstation-edition/) |
| H100 PCIe 80 GB | $32,200 | Oct 20, 2026 | Vendor offer | [Viperatech](https://viperatech.com/product/nvidia-h100-enterprise-pcie-4-80gb) |
| H200 NVL | $36,000 | Oct 20, 2026 | Vendor offer, tier of 20 to 49 units, minimum order 20 | [Gatewell](https://gatewellusa.com/ai-compute/p/nvidia-h200-nvl) |

The fleet comparison in Figure 2 is an idealized bandwidth calculation with stated assumptions, not a measured throughput, and it ignores compute limits, host systems and power. Benchmark figures for Bonsai 2 27B are the publisher’s own. Our local results come from one RTX 4070 and are described with their conditions in each report.

1.  Shashank Verma and Neal Vaidya, [“Mastering LLM Techniques: Inference Optimization”](https://developer.nvidia.com/blog/mastering-llm-techniques-inference-optimization/), NVIDIA Technical Blog, 2023. [↩](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fnref-decode) [↩2](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fnref-decode-2)
    
2.  Memory and bandwidth specifications: NVIDIA, [GeForce graphics card comparison](https://www.nvidia.com/en-us/geforce/graphics-cards/compare/); Michael Andersch et al., [“NVIDIA Hopper Architecture In-Depth”](https://developer.nvidia.com/blog/nvidia-hopper-architecture-in-depth/), 2022; NVIDIA, [H200 Tensor Core GPU](https://www.nvidia.com/en-us/data-center/h200/); NVIDIA, [RTX PRO 6000 Blackwell Workstation Edition datasheet](https://www.nvidia.com/content/dam/en-zz/Solutions/data-center/rtx-pro-6000-blackwell-workstation-edition/workstation-blackwell-rtx-pro-6000-workstation-edition-nvidia-us-3519208-web.pdf). The PCIe and SXM versions of the Hopper chips have different specifications; the figure uses the PCIe-form-factor cards (H100 PCIe, H200 NVL). [↩](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fnref-specs)
    
3.  Amey Agrawal et al., [“Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve”](https://www.usenix.org/conference/osdi24/presentation/agrawal), OSDI 2024. [↩](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fnref-sarathi)
    
4.  Ji Lin et al., [“AWQ: Activation-aware Weight Quantization for On-Device LLM Compression and Acceleration”](https://arxiv.org/abs/2306.00978), MLSys 2024. A general reference for low-bit weight quantization, not the method or evidence behind the Bonsai figures. [↩](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fnref-awq)
    
5.  Prism ML, [Ternary Bonsai 2 27B model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf). [↩](https://research.honorlyai.com/the-case-for-gaming-cards/#user-content-fnref-bonsai)

---

This is a full-text mirror of [The case for gaming cards](https://research.honorlyai.com/the-case-for-gaming-cards/), by Trevor Rosato, published by Honorly Research. Figures and interactive elements are on the original page. Index of all papers: [github.com/trevor050/research](https://github.com/trevor050/research).
