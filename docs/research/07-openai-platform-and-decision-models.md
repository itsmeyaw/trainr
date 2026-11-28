# 07 — OpenAI platform, the Decisions API and decision models for the trainr judge

**Researched: 2026-11-28**

**Scope.** This document covers what the OpenAI API platform offers trainr's text-only judge in late November 2026:

- the Decisions API (`POST /v1/decisions`, `gpt-6-luna`);
- competing "decision models", and whether they run on Bedrock;
- other OpenAI models (the healthcare configurations, GPT-6.2 for rationales, audio and video);
- data-protection terms, compared with using the same models through Amazon Bedrock and with the all-Claude-on-Bedrock plan from docs 04 and 06 [44].

I did not call any OpenAI API. API facts come from OpenAI and AWS documentation. Quality evidence comes from third-party benchmarks, and none of those has been peer reviewed.

---

## TL;DR

1. **The Decisions API is real and generally available:** limited preview at DevDay on 2026-09-29, public beta on 2026-10-06, GA on 2026-10-22 [3][4][45]. It is `POST /v1/decisions`, and **`gpt-6-luna` is the only model**. A request takes 1–400 questions: `predicate` returns P(true); `choice` (2–255 options) returns per-option probabilities and a `confidence`; `score` (2–10 ordered levels) returns per-level probabilities, an expected index and a `confidence`. Inputs are text, images, JSON and conversation items; **audio, video and files are not accepted** [1][2].
2. **It returns no rationale, quote or evidence span.** OpenAI itself points to Structured Outputs for explanations [1], so every quote trainr cites would still have to come from a generative model.
3. **It is very cheap:** $0.10 per million input tokens, free output, $0.01/M cached, +10% for US/EU regional processing [1][3][6]. One pass over 100 indicators costs about **$0.004**. There is **no Batch and no Flex/Fast/Pro tier for Decisions**; the `gpt-6-luna-fast`, `-flex` and `-pro` IDs in some catalogues are gateway aliases for Responses-API tiers and reasoning mode, not OpenAI model IDs [2][6][11][13].
4. **Independent calibration evidence is weak, and OpenAI publishes none** (it says to set thresholds from your own labels [1]). Third-party results: 60.2 on the Artificial Analysis Decision Index v2.1, about 24th of 26 decision models [29][30]; 17th of 32 on DecisionBench with ECE 0.140 [35]; ECE 0.07–0.35 across five studies, overconfident, probabilities rounded to two decimals [31]–[35]; 54% against Jev's 84% on multi-step logic [33]; but 97.7% on rheumatology exam questions [36].
5. **Outputs are effectively deterministic:** repeated runs return identical probabilities [32][34][35], so "3–5 runs" add nothing unless the questions are reworded. The only snapshot is the moving alias `gpt-6-luna` [5], so answers can drift without notice [34].
6. **General LLMs beat decision models on decision quality.** On Decision Index v2, Claude Haiku 5.5 (Max) scores 77 and GPT-6 Luna (Max) 76, against 73 for the best decision model; Haiku passes 92% of AA-Paperclip documents against 63%. Decision models win only on latency and cost [29], which barely matter for trainr's offline scoring.
7. **Bedrock's `openai.gpt-6-luna` is chat-only** (Responses, Chat Completions, Converse, Invoke) with **no Decisions semantics** [14][22]. It costs $0.10/$0.50 through global inference and $0.11/$0.55 US-geo or in-Region, and EU Regions reach it only through global routing [22]. **Bedrock hosts no decision model** [26]; open-weight ones (Strands Decider 2B, Liquid d1-2B) can be self-hosted in the AWS account [27][28][39].
8. **OpenAI-direct data terms:** no training on API data by default; abuse-monitoring logs kept up to **30 days**; `/v1/decisions` eligible for ZDR, PSP and HIPAA under a BAA, but **ZDR needs OpenAI's approval** and can be withdrawn for a model after written notice; prompt-cache data can stay on GPUs up to 24 h; EU processing via `eu.api.openai.com` at +10%, sales-gated [8][9][15][16]. Using Decisions means **transcripts leave AWS**.
9. **The healthcare configurations don't apply to trainr.** Released 2026-11-24 (the announcement post is dated 2026-11-16), they are a clinical-evidence Q&A harness with a medical search index, on the Responses API only, at base-model prices [4][17][18]. **No OpenAI API model accepts video** [20].
10. **Opinion:** keep the all-Claude-on-Bedrock judge. Use Decisions, if at all, as a cheap second opinion from another model family during validation, and adopt it only if it measurably improves abstention on trainr's labelled data (see Recommendations).

---

## Comparison table

| Model / endpoint | For | Inputs | Outputs (incl. scores) | Context | Price, $/M in / out | Data-retention terms | Availability | Src |
|---|---|---|---|---|---|---|---|---|
| **Decisions API** `POST /v1/decisions` + `gpt-6-luna` | Typed classify, route, score | Text; images (URL or base64, no `file_id`); `input_json`; messages and tool items. No audio, video or files | `predicate` → p; `choice` → choice + probabilities + confidence; `score` → expected index + per-level probabilities + confidence; `refusal`. **No text** | Not stated for the endpoint. Model: 1.05M (922K input). Input string ≤10,485,760 chars | 0.10 / **free**; cached 0.01; 30-min cache write 0.125; +10% regional; ×2 above 272K | 30-day abuse logs by default. Eligible for ZDR, PSP and Safety Retention. HIPAA with a BAA | OpenAI only. Processing in US or EU | [1][2][6][8][9] |
| `gpt-6-luna` (Responses / Chat) | Cheap generative judge | Text, image | Text, JSON schema; logprobs only with reasoning off | 1.05M / 128K | 0.10 / 0.50; Batch and Flex −50%; Fast ×2 | `/v1/responses`: ZDR-eligible | OpenAI; Bedrock | [5][6][7][13] |
| `openai.gpt-6-luna` (Bedrock) | Same model, chat APIs only | Text, image | Text, JSON schema | 1.05M / 128K | 0.10 / 0.50 global; 0.11 / 0.55 US geo or Mantle | AWS keeps flagged traffic ≤30 days; full ZDR on request; nothing shared with OpenAI | `us.`/`global.` on runtime; Mantle in us-east-1 only; EU Regions → global | [22][24][25] |
| `gpt-6.2-sol` | Rationale writer or generative judge | Text, image (no audio or video) | Text, structured outputs, reasoning summaries | 1.05M / 128K | 2 / 10; cached 0.10; Batch −50% | ZDR-eligible; US/EU residency | OpenAI; Bedrock `openai.gpt-6.2-sol` (EU via global only) | [6][19][20][23] |
| `gpt-6.2-astra` | Hardest tasks | Text, image | Text | 1.05M / 128K | 8 / 40 | As above | OpenAI; Bedrock | [6][19][20] |
| `gpt-6.1-terra` | Mid-price writing and vision | Text, image | Text | 1.05M / 128K | 1 / 5 | As above; US/EU only | OpenAI; Bedrock | [6][9][20] |
| `gpt-6.2-sol-healthcare`, `gpt-6.2-astra-healthcare` (also `gpt-6.1-sol-` and `gpt-6-astra-healthcare`) | Clinical Q&A with medical search | Text, image | Text with citations | Same as base model (no model page) | 2 / 10 and 8 / 40 (promotional, at least until 2026-12-31); Fast ×2; no Batch | A BAA is needed for PHI; web-search terms apply | OpenAI Responses API only | [4][6][17][18] |
| `gpt-audio-1.5` | Audio in and out | Text, audio | Text, audio | 128K / 16K | Text 2.5 / 10; audio 32 / 64 | Chat Completions terms | OpenAI; Chat Completions only | [6][20] |
| *Baseline:* Claude Opus / Sonnet / Haiku 5.5 on Bedrock | Current judge plan | Text, image | Text, structured outputs | 1M / 128K | 4 / 20; 2 / 10; 0.10 / 0.50 | Stays in AWS; retention mode `none` possible | Bedrock, including `eu.` profiles | [44] |

---

## Details

### 1. The Decisions API

**Request.** A request has these fields [2]:

- `model`: only `gpt-6-luna`.
- `input`: a string, or an ordered list of user, developer, system or assistant messages and function or custom-tool calls and outputs.
- `questions`: 1 to 400.
- Optional `prompt_cache_key`, `prompt_cache_options` (implicit or explicit breakpoints, 30-minute TTL) and `safety_identifier`.

There is **no `temperature`, `seed`, reasoning-effort, `service_tier` or `store` parameter**.

**Answers.** Answers come back in question order [1][2]:

- `predicate`: a probability only, with no confidence field.
- `choice`: typed values (string or boolean) with optional descriptions. Returns the choice, a probability for every option, and `confidence`. It picks **one label only**; for multi-label, ask separate predicates.
- `score`: levels listed from lowest to highest. Returns `score`, the probability-weighted mean of the 0-based level indices, so it can fall between levels. Also returns per-level probabilities and `confidence`.
- `refusal`: any question can return this, and the other questions are still answered.

OpenAI calls the probabilities "estimates" and tells users to "use labeled examples from your application to set thresholds" [1]. It **does not claim calibration** and **does not define `confidence`** (**UNVERIFIED** how `confidence` is computed).

**Inputs and limits** [1][2]:

- Images: base64 data URLs or public HTTPS URLs, with `detail` set to low, high, auto or original.
- `input_json`: user role only. Limits are 32 nesting levels, 10,000 values and 256 KiB of compact JSON.
- Developer and system messages: text only.
- Not supported: files, audio and item references.
- Size limits: a string input up to 10,485,760 characters, up to 131,072 input items, up to 16,384 parts per message.
- The context limit for this endpoint is not documented. The underlying model accepts 922K input tokens [5], and OpenAI says long-context multipliers apply, which suggests prompts over 272K are accepted (**UNVERIFIED**).

**Prompt caching** [1]. The cacheable prefix must be at least 1,024 tokens. By default the breakpoint sits at the end of the shared `input`. Question text is never cached.

**Python SDK** [42]. Support arrived in `openai` 3.26.0 on 2026-10-06 (PR #4033). AgentScope and AG2 already wrap it [43]. Minimal example, from the docs [1][2]:

```python
# pip install "openai>=3.26.0"
from openai import OpenAI

client = OpenAI()
decision = client.decisions.create(
    model="gpt-6-luna",
    input="The package arrived with a broken screen.",
    questions=[{
        "type": "predicate",
        "name": "damaged",
        "instructions": "Does the customer report a damaged item?",
    }],
)
answer = decision.answers[0]
if answer.type == "refusal":
    print(f"Refused: {answer.name}")
elif answer.type == "predicate":
    print(answer.probability)       # the reference example returns 0.95
print(decision.usage.input_tokens)  # output_tokens is always 0
```

The shape a trainr request would take is below. It is illustrative and untested: `RULES` holds the judge rules, and each indicator supplies the doctor turns to read.

```python
evidence = {"utterances": utts, "events": events, "case": case_file}  # stays under the JSON limits above
decision = client.decisions.create(
    model="gpt-6-luna",
    input=[{"role": "user", "content": [
        {"type": "input_text", "text": RULES},     # cacheable prefix, at least 1,024 tokens
        {"type": "input_json", "data": evidence},
    ]}],
    questions=[{"type": "predicate", "name": ind.id,
                "instructions": f"Consider only doctor turns {ind.window}. {ind.observable}"}
               for ind in indicators],              # at most 400 per request
)
```

**Latency.**

- OpenAI claims it is "about 10x faster than the Responses API" [1].
- Measured, median: 118 ms through Decisions against 1,188 ms for Luna through Responses [31].
- Measured elsewhere: median 219 ms and p90 379 ms [33]; p50 434 ms for text and 924 ms for images [35]; 206 ms per task [29].

**Rate limits.** There is no table specific to Decisions. Luna's per-tier limits range from 5,000 requests and 2M tokens per minute (Build) to 30,000 requests and 180M tokens per minute (Grow) [12]. Whether Decisions shares them is **UNVERIFIED**.

**Pricing details** [1][6][31]:

- Cache writes are charged since GA; during the public beta they were free [45].
- One measurement found that each extra question adds about **154 billed input tokens** on Luna, against 17 on Jev and 49 on Gemini. The same measurement found the shared input billed once per request; OpenAI does not state this.
- `/v1/decisions` is not a Batch endpoint [11].
- The Flex tier is being wound down and won't be added to new models [6].

**Determinism and drift.**

- With no sampling controls, repeated calls returned identical results in three studies: both runs of every item [32], three same-day runs [34], and a 0.0% flip rate [35].
- One author saw results move between runs two weeks apart [34]. The only snapshot is the alias `gpt-6-luna` [5], so there is no way to pin a version.
- Probabilities have two decimals. On BoolQ, 287 of 396 answers came back as 1.00, and 17 of those were wrong [31].
- In one study, 12 ordinary banking and SMS messages were refused without explanation [34].

**Independent evidence on accuracy and calibration** (OpenAI publishes none):

| Study (date) | Task | Decisions (`gpt-6-luna`) | Comparator |
|---|---|---|---|
| Artificial Analysis Decision Index v2.1 (Nov 2026) [29][30] | 6 evaluations; score combines accuracy and Brier | **60.2**, ranked 24th–25th of 26–27 | Best decision model 74.8; Claude Haiku 5.5 Max 77 (v2) |
| DecisionBench (2026-11-21) [35] | Text decisions | 71.3, 17th of 32; **ECE 0.140** (second-worst shown) | Gemini Decision 1: 75.1 |
| Vikawork (2026-11-14) [31] | BANKING77 / BoolQ / SST-5 | 77.9 / 86.6 / 53.8%; ECE 0.093 / 0.084 / 0.236 | Jev: 81.0 / 89.0 / 56.5%; Luna through Responses: 81.5% |
| Orden, Zenodo (2026-11-15) [32] | Is a MATH-500 answer correct? Plot facts from TV transcripts | Brier 0.295 (a constant 0.5 scores 0.250); ECE 0.242; **overconfident on transcripts** | Jev: 0.174 / 0.057 |
| Hard-Decisions (2026-11-16) [33] | ProofWriter multi-step logic | 54.0 / 56.3%; AUROC 0.57 / 0.62; ECE 0.35 / 0.31 | Jev: 83.8 / 89.3%; Luna through chat: 64.1 / 65.0% |
| Kannaiah (2026-10-24) [34] | SMS spam / BANKING77 | 97.8 / 78.3%; overconfident (ECE 0.067) | Embeddings + logistic regression: 94.7% on BANKING77 |
| Madrid-García et al., arXiv (2026-10-29) [36] | Rheumatology exam MCQs / diagnostic vignettes | **97.7** / 63.5%; AUROC 0.876; answers at p ≥ 0.90 were 95.5% correct | GPT-6 Sol: 99.4 / 76.9% |

Liquid AI reports a 7.2-point calibration error for Luna on Decisions against 0.8 for its own d1.2-ultra, across 22,505 questions. That is a vendor claim [39].

**What OpenAI recommends it for** [1]: classification, routing, prioritising, choosing an agent's next action, and voice triggers. The guide advises writing "questions around observable criteria", separating concerns, and sending dependent decisions as separate requests. That matches trainr's indicator design.

### 2. Decision models versus general LLM judges

- **Generative judges are more accurate; decision models are cheaper and faster** [29]. On Decision Index v2:
  - Claude Haiku 5.5 (Max) scores 77 and GPT-6 Luna (Max) 76.
  - The best decision model scores 73.
  - Haiku and Luna cost $6,240 and $1,530 per million tasks and take 32.65 s and 11.34 s per task. The best decision model costs $102 and takes 275 ms.
- **"Reading versus deriving"** [37]. A decision judge (Jev) came **within 3 points of GPT-6 where the verdict can be read off the text**, at 0.36% of the fee. It **fell behind where the verdict must be derived** (maths, code, logic).
  - A cascade works: accept the decision judge's verdict when confident, otherwise escalate. At a threshold of 0.9 it beat GPT-6 by 0.9 points at 41% of the fee.
  - The threshold must be set on the target workload. The paper uses about 100 labels and a lower-confidence-bound rule.
- **AWS guidance** [27] says decision models are "not a replacement" for LLM evaluators and should be used as a screening gate. Validate each question against the majority vote of 3 human labellers. Set thresholds per evaluator. Re-validate after any change of wording or model.
- **For trainr:** read-off checks (open question asked, emotion named, summary given) suit decision models once code pins the evidence window. Sequence and timing checks ("responded to the cue before changing topic") need derivation, so compute them in code or leave them to the generative judge. Earlier research found agreement weakest on interpersonal items [44].

**Landscape.** These are brief; none is a first-party Bedrock model [26].

| Model (maker) | Access | Inputs | $/M input | Notes |
|---|---|---|---|---|
| Jev 1.14 (TypeSafe) [38] | Hosted `POST /v1/systemone` | Text, images | 0.042 | 64K tokens per request and 32K per question (262K opt-in). Not trained on customer data. AWS shows it called from AgentCore through Lambda [27] |
| d1.2 / d1.2-ultra (Liquid AI) [39] | Hosted, System One-compatible | Text, images, audio | 0.02 / 0.042 | 65,536 tokens per question; 128 questions; multi-label `choice`; spans. Ranked 2nd on the index (74.8) [30]. Open-weight **d1-2B / d1-omni-2B** can be self-hosted (LFM Open License) |
| Gemini Decision 1 (Google, 2026-11-11) [40] | Gemini API v1beta; not on Vertex AI | Text, image, **video**, audio, PDF | 0.10 | 262,144 tokens; up to 1,000 questions; no Batch. Free-tier data is used to improve Google's products |
| Laya (Convai) [41][36] | Open weights | English text | Self-host | 421M parameters; 512-token budget per question; near chance on the rheumatology benchmark |
| Strands Decider 2B [27][28] | Open source | Text | Self-host | AWS runs it on EC2 inside the VPC. SageMaker hosts decision models through the llama.cpp container |

**Does Bedrock expose Decisions?** No. `openai.gpt-6-luna` supports Responses and Chat Completions on both Bedrock endpoints, plus Converse and Invoke on bedrock-runtime [22]. OpenAI's Bedrock guide lists only Responses and Chat Completions [14].

You can force an enum answer with a strict JSON schema, but you get no probabilities. Logprobs on Bedrock are **UNVERIFIED**. On OpenAI direct, logprobs work only with reasoning off, and they were very overconfident: answers stated at 99% or more were right 68% of the time on ProofWriter [33].

### 3. Other OpenAI models

**Healthcare configurations** [4][6][17][18].

- They pair GPT-6.2 Astra or Sol (and the older 6 Astra and 6.1 Sol) with "a harness tailored to clinical questions". When web search is on, they search "a dedicated index of medical sources", and web search must be on to use that index.
- They run on the Responses API only. They are not in the model catalogue or on Bedrock. Prices equal the base models and are promotional until at least 2026-12-31.
- On HealthBench Professional (525 physician-written tasks), GPT-6.2 Astra with the healthcare configuration scored 74.4% (length-adjusted), 6.3 points above Claude Fable 5.2 with web search. It answered in 23 s, and cost $1.37 per scored response against $2.90.
- Access "does not by itself authorize" PHI; that needs a BAA and the right account settings. Web search with live internet access is not HIPAA-eligible [8].
- They are **irrelevant to trainr's communication criteria.**

**Rationale writers** [6][19][20][46].

- **GPT-6.2 Sol** ($2/$10, 1.05M context, 128K output) is OpenAI's "go-to model for everyday work". It rejects reasoning effort `none`, supports structured outputs and Batch (−50%), and offers US/EU residency.
- GPT-6.2 Astra costs $8/$40. GPT-6.1 Terra costs $1/$5 and is pitched for "clear, natural writing".
- With reasoning on, `temperature`, `top_p` and `logprobs` are rejected.
- GPT-6.2 writes "more concise and direct by default". Reusable instructions go in a developer message so they can be cached.
- I found no evidence that GPT-6.2 Sol writes more faithful, evidence-grounded rationales than Claude Sonnet or Opus 5.5, or the reverse (**UNVERIFIED**). It costs the same as Sonnet 5.5.

**Video and audio.**

- **No OpenAI API model accepts video.** The GPT-6.2 and 6.1 model pages list audio and video as unsupported [20], and the Videos API (generation) shut down on 2026-09-24 [8].
- `gpt-audio-1.5` handles text and audio in and out, on Chat Completions only. It has a 128K context and a 2024-09-30 knowledge cutoff, and costs $32/$64 per million audio tokens [6][20]. Audio is covered by another agent.

### 4. Data controls

| Topic | OpenAI API direct | Same OpenAI models through Bedrock |
|---|---|---|
| Training | **No** since 2023-03-01, unless you opt in; `/v1/decisions` row: "No" [8] | AWS shares no content with OpenAI in any current mode [14][24] |
| Default retention | Abuse-monitoring logs ≤30 days for `/v1/decisions` and `/v1/responses`. Decisions keeps no application state [8] | Flagged traffic kept ≤30 days inside AWS for automated abuse detection [25] |
| Zero retention | ZDR or Modified Abuse Monitoring after **OpenAI approval** [8]. See exceptions below | Mode `none` writes nothing to durable storage [24]. OpenAI frontier models need ZDR approved by the AWS account team [25]; without it, `none` presumably blocks them (inferred) |
| Residency | Storage in 10 regions. **Decisions processed in US or EU (EEA + CH)**: +10%, sales-gated, set per project. "System data" is excluded [9] | GPT-6 Luna and 6.2 Sol have **no EU geo profile**; EU Regions route globally [22][23] |
| HIPAA | Self-serve BAA (since 2026-10-05) needs a history of API usage. It also requires Modified Retention unless OpenAI says otherwise. `/v1/decisions` is eligible [4][15][16] | HIPAA status of OpenAI models on Bedrock: **UNVERIFIED** |
| Certifications | SOC 2 Type 2; ISO 27001/27017/27018/27701; ISO 42001; CSA STAR Level 1 [21] | AWS's compliance programme |
| Private network | Private Link works for **Azure only** [47] | Stays inside AWS |

OpenAI's ZDR has these exceptions:

- Image inputs are scanned for CSAM and may be retained [8].
- The prompt-cache key/value data can stay on GPUs for up to 24 h [8].
- With written notice, OpenAI can make a model ineligible for ZDR for a customer [8]:
  - **Private Retention with PSP:** content is kept encrypted, without human review.
  - **Safety Retention:** flagged content may be reviewed by humans.
- **ZDR with PSP** writes encrypted safety records to the customer's own S3 bucket, under customer-managed keys (EKM) [10].
- `/v1/batches` and `/v1/evals` are **not** ZDR-eligible [8].

### 5. Fit for trainr

**Pattern under test.** A decision model labels each yes/no indicator with P(yes). Code thresholds that probability or abstains. A chat model writes the rationale and cites utterance IDs, and code checks the citations.

**Feasibility.** Technically trivial. All 100 predicates fit in one request, and the evidence can go in as `input_json`: about 2,700 values, well under the 10,000 limit. A pass costs about $0.004 and takes under a second.

**Failure modes and mitigations:**

1. **No evidence comes back.** The writer has to find evidence itself and may rationalise a wrong label. Mitigation: give it the windows, not the label. If it can't find evidence for a "yes", abstain.
2. **Overconfidence and two-decimal rounding.** An abstention band such as 0.2–0.8 catches few errors [31][33]. Mitigation: recalibrate per indicator family on trainr's labels. Accept the probability only if its AUROC on trainr data is high enough; recalibration cannot raise AUROC [33].
3. **Identical runs.** Repeated passes vote the same way. Build an ensemble from reworded questions, reordered evidence or another model family.
4. **Weak at multi-step reasoning** [33][37]. Do ordering and timing in code. Use the scenario script's planted-cue timestamps to fix windows, and ask only local "is X present here" questions.
5. **Refusals** [34], possibly more often on sensitive scenario content (**UNVERIFIED**). Fall back to the generative judge.
6. **Drift on an unpinned alias** [5][34]. Keep a frozen regression set and re-validate on a schedule.
7. **Easy to ask the wrong question.** `score` returns an expected index, not an anchored grade. Questions such as "is the doctor anxious?" are just as easy to ask. Keep scores computed in code and questions about behaviour only (EU AI Act).
8. **Data boundary.** Doctors' words would leave AWS, adding a second processor, a second DPA, a ZDR approval and EU-residency setup.

**Compared with all-Claude-on-Bedrock**

| | Decisions + GPT-6.2 Sol (OpenAI direct) | All Claude on Bedrock [44] |
|---|---|---|
| Data stays in AWS | No | Yes; `none` mode and `eu.` profiles |
| Indicator quality evidence | Luna on Decisions ranks 24th of 26 on AA's index and has the second-worst ECE on DecisionBench [29][30][35] | Haiku 5.5 (Max) scores above every decision model on the Decision Index [29]; Sonnet and Opus are untested there |
| Confidence signal | Continuous but overconfident; deterministic | Coarse vote fraction across runs |
| Evidence quotes and IDs | Writer only | Returned in the same structured call |
| Judge cost per interview | ≈ $0.37 | $0.77–2.31 (Sonnet × 1–3) |
| Vendors | Two | One |

---

## Cost sketch (15-minute interview)

**Assumptions:**

- Transcript of 3,000–4,000 words with IDs and timestamps: about 6,000 tokens.
- 200 events at about 30 tokens each: about 6,000 tokens.
- Case file and rules: about 4,000 tokens.
- So the shared evidence is E ≈ 16,000 tokens.
- 100 indicators × (80 tokens of text + 154 tokens of measured overhead [31]) ≈ 23,400 tokens.
- Rationale pass: 25,000 tokens in, 30,000 out (including reasoning).
- Generative judge pass: 25,000 tokens in, 60,000 out, the same as doc 04's Opus assumption [44].
- Perception pipeline (everything except the judge) ≈ $1.4, from doc 04's ≈ $2.9 total minus the $1.53 Opus judge [44].
- EU regional processing adds 10% on OpenAI.

| Item | Tokens per pass | Cost per pass |
|---|---|---|
| Decisions, 100 predicates | 39,400 in | **$0.0039** (EU $0.0043) |
| Decisions × 5 reworded passes (shared input cached) | ≈ 133K new + 64K cached | ≈ $0.015 |
| GPT-6.2 Sol rationale | 25K / 30K | $0.35 |
| GPT-6.2 Sol as full indicator judge | 25K / 60K | $0.65 |
| Claude Sonnet 5.5 judge / Opus 5.5 judge [44] | — | $0.77 / $1.53 |
| Claude Haiku 5.5 judge (same tokens) | 25K / 60K | $0.03 |

| Design | Judge cost | + pipeline ≈ $1.4 | Under $5? |
|---|---|---|---|
| A. Decisions × 5 + GPT-6.2 Sol rationale × 1 | $0.37 | ≈ $1.8 | Yes |
| B. Claude Sonnet 5.5 × 3 (doc 04) | $2.31 | ≈ $3.7 | Yes |
| C. B plus Decisions × 5 as a cross-check | $2.33 | ≈ $3.7 | Yes |
| D. Haiku 5.5 × 5 for indicators + Sonnet rationale × 1 | ≈ $0.50 | ≈ $1.9 | Yes |
| E. Opus 5.5 × 3 | $4.59 | ≈ $5.9 | No |

Cost does not decide between these designs. Accuracy, data boundary and operational load do.

---

## Risks, caveats, open questions

- **Benchmark quality.** All quality evidence is third-party and unaudited. Several studies used LLMs to help with labels or code [32]. Most use public data that may be in training sets. **None covers clinical-communication transcripts**, so trainr must measure on its own data.
- **Undocumented by OpenAI:** how `confidence` is computed, the endpoint's context limit, rate limits for Decisions, image limits, and per-question billing. Some vendor claims (Liquid, TypeSafe) are self-reported.
- **Conflicting dates:** the healthcare post is dated 2026-11-16 [18], but the changelog shows 2026-11-24 [4]. The leaderboard rank depends on the snapshot: 24th of 26 [30] or 25th of 27 [29].
- **ZDR is not guaranteed.** It needs approval and has exceptions (Safety Retention). Bedrock ZDR for OpenAI models is also approved case by case [25].
- **EU users.** On OpenAI, EU residency needs a new EU project with sales approval. On Bedrock, GPT-6.x is reachable from the EU through global routing only.
- **Open:** does OpenAI's DPA, ZDR and EU residency satisfy trainr's buyers (medical schools, hospitals)? That needs legal review.
- **Open:** do Decisions questions over a 16K-token transcript find evidence reliably, or must each question get a window? Untested.

---

## Recommendations for trainr (opinion)

1. **Don't use the Decisions API as the primary indicator judge.** It returns no evidence, which is trainr's core requirement. Its probabilities are among the worst-calibrated of the decision APIs tested, and repeat runs add nothing. It also moves transcripts outside AWS. Keep the all-Claude-on-Bedrock design from docs 04 and 06.
2. **Run one cheap bake-off** on the labelled validation set. Compare, per indicator:
   - Sonnet 5.5 × 3;
   - Haiku 5.5 at high effort × 5;
   - Decisions predicates with windows fixed in code;
   - optionally, a self-hosted Strands Decider 2B or d1-2B inside the AWS account.

   Measure κ against the human majority, the confidence signal's AUROC, selective accuracy at 80–90% coverage, and ECE after recalibration. Decisions costs about $1.50 for 100 interviews at five passes. Use mock data only, under a DPA and with ZDR requested.
3. **Adopt Decisions only as a disagreement signal**, and only if it beats Claude-only abstention in that test. When Claude's vote and Decisions' probability disagree, abstain or send the case to human review. Never take evidence from it.
4. **Fix the evidence windows in code**, whichever judge you choose. Planted-cue timestamps and expected actions give each window. Ask read-off questions about the window, and derive order and timing deterministically. This helps every judge [37].
5. **Rationales:** stay with Claude on Bedrock. GPT-6.2 Sol costs the same and is on Bedrock, but OpenAI models there keep flagged traffic and route EU requests globally. Treat it only as the cross-family check doc 04 already planned.
6. **Skip** the healthcare configurations, anything involving video, and Gemini Decision 1 (it runs on Google's Gemini API outside AWS, and its free-tier data is used to improve Google's products).

---

## References

All accessed 2026-11-28. "n.d." means no date is shown on the page.

1. *Decisions* (guide). OpenAI. https://developers.openai.com/api/docs/guides/decisions — n.d. (GA version, after 2026-10-22).
2. *Create a decision* (API reference). OpenAI. https://developers.openai.com/api/reference/resources/decisions/methods/create — n.d.
3. *Build more responsive apps with the Decisions API*. OpenAI. https://openai.com/index/decisions-api — 2026-10-22.
4. *API changelog*. OpenAI. https://developers.openai.com/api/docs/changelog — entries 2026-09-22 to 2026-11-24.
5. *GPT-6 Luna* (model page). OpenAI. https://developers.openai.com/api/docs/models/gpt-6-luna — n.d.
6. *Pricing*. OpenAI. https://developers.openai.com/api/docs/pricing — n.d.
7. *Introducing GPT-6 Sol and Luna*. OpenAI. https://openai.com/index/introducing-gpt-6-sol-and-luna/ — 2026-09-22 (updated 2026-11-17).
8. *Data controls in the OpenAI platform*. OpenAI. https://developers.openai.com/api/docs/guides/your-data — n.d.
9. *Data residency*. OpenAI. https://developers.openai.com/api/docs/guides/data-residency — n.d.
10. *ZDR with Private Safety Processing*. OpenAI. https://developers.openai.com/api/docs/guides/private-safety-processing — n.d.
11. *Batch API*. OpenAI. https://developers.openai.com/api/docs/guides/batch — n.d.
12. *Rate limits*. OpenAI. https://developers.openai.com/api/docs/guides/rate-limits — n.d.
13. *Reasoning models* (reasoning mode `pro`); *Fast mode*. OpenAI. https://developers.openai.com/api/docs/guides/reasoning ; https://developers.openai.com/api/docs/guides/fast-mode — n.d.
14. *OpenAI on Amazon Bedrock*. OpenAI. https://developers.openai.com/api/docs/guides/amazon-bedrock — n.d.
15. *HIPAA eligible products and functionality*. OpenAI Help Center. https://help.openai.com/en/articles/20001069 — updated about 2026-11-10.
16. *Getting a Business Associate Agreement for the OpenAI API*. OpenAI Help Center. https://help.openai.com/en/articles/8660679 — updated about 2026-11-02.
17. *Healthcare model configurations in the OpenAI API*. OpenAI Help Center. https://help.openai.com/en/articles/20001656 — updated about 2026-11-26.
18. *More ways to move care forward with ChatGPT for Healthcare*. OpenAI. https://openai.com/index/more-ways-to-move-care-forward-with-chatgpt-for-healthcare/ — 2026-11-16.
19. *Introducing GPT-6.2 Astra and Sol*. OpenAI. https://openai.com/index/introducing-gpt-6-2-astra-sol/ — 2026-11-17.
20. Model pages for GPT-6.2 Sol, GPT-6.2 Astra, GPT-6.1 Terra and GPT-Audio-1.5. OpenAI. https://developers.openai.com/api/docs/models/gpt-6.2-sol (and sibling pages) — n.d.
21. *Security & privacy*. OpenAI. https://openai.com/security-and-privacy/ — n.d.
22. *GPT-6 Luna* (Bedrock model card). AWS. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-6-luna.html — n.d.
23. *GPT-6.2 Sol* (model card); *OpenAI models*. AWS. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-6-2-sol.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards-openai.html — n.d.
24. *Data retention* (Bedrock). AWS. https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html — n.d.
25. *Amazon Bedrock abuse detection*. AWS. https://docs.aws.amazon.com/bedrock/latest/userguide/abuse-detection.html — n.d.
26. *Models at a glance* (Bedrock). AWS. https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html — n.d.
27. *Use decision models with Amazon Bedrock AgentCore Evaluations*. AWS ML Blog. https://aws.amazon.com/blogs/machine-learning/use-decision-models-with-amazon-bedrock-agentcore-evaluations/ — 2026-11-04.
28. *Deploy decision models with llama.cpp on Amazon SageMaker AI*. AWS ML Blog. https://aws.amazon.com/blogs/machine-learning/deploy-decision-models-with-llama-cpp-on-amazon-sagemaker-ai/ — 2026-10-12.
29. *Introducing the Artificial Analysis Decision Index v2*; Decision Index v2.1 leaderboard; *GPT-6 Luna (Decisions)*. Artificial Analysis. https://artificialanalysis.ai/articles/decision-index-v2 ; https://artificialanalysis.ai/evaluations/artificial-analysis-decision-index ; https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions — 2026-11-08 (v2.1 released 2026-11-11).
30. *Artificial Analysis Decision Index v2.1* (mirror). BenchLM. https://benchlm.ai/benchmarks/artificial-analysis-decision-index — snapshot 2026-11-23 (secondary source).
31. *Decision models: when they say 90%, how often are they right?* Vikawork (GitHub). https://github.com/vikawork/decision-models-calibration — 2026-11-14.
32. Orden, T. S. *An independent calibration check of three decision-model APIs*. Zenodo. https://doi.org/10.5281/zenodo.24243016 — 2026-11-15.
33. *OpenAI Decisions API benchmark* (Hard-Decisions). Anthus AI Solutions. https://hard-decisions.anth.us/openai-decisions-api-preview/ — data as of 2026-11-16.
34. Kannaiah, S. K. *Typed decision models, part 2: testing the Decisions API probabilities*. https://saikirank.dev/blog/decisions-api-classifiers/ — 2026-10-24.
35. *GPT-6 Luna Decisions benchmark*. DecisionBench (operator not verified). https://decisionbench.dev/models/gpt-6-luna-decisions — as of 2026-11-21.
36. Madrid-García, A. et al. *Decision and System One models in rheumatology*. arXiv:2610.40318. https://arxiv.org/abs/2610.40318 — 2026-10-29.
37. Li, Y. et al. *JEV-as-a-Judge: Accept When Confident, Escalate When Unsure*. arXiv:2609.26550. https://arxiv.org/abs/2609.26550 — 2026-09-22, revised 2026-10-29.
38. *System One*; *Models*. TypeSafe AI. https://docs.typesafe.ai/concepts/system-one ; https://docs.typesafe.ai/models — n.d.
39. *Decision Models*; *d1.2*; *d1.2: State-of-the-Art Omnimodal Decision Models*. Liquid AI. https://docs.liquid.ai/lfm/models/decision-models ; https://docs.liquid.ai/lfm/models/d1 ; https://www.liquid.ai/blog/d1-2 — n.d.
40. *Gemini Decisions API: Fast, calibrated multimodal decisions*; *Gemini Decision 1* model page. Google. https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/ ; https://aistudio.google.com/docs/models/gemini-decision-1 — 2026-11-11.
41. *laya*. Ollama library (Convai Innovations model). https://ollama.com/library/laya — n.d.
42. *feat(api): add standalone Decisions support* (#4033). openai/openai-python, GitHub. https://github.com/openai/openai-python/pull/4033 — 2026-10-06 (released in v3.26.0).
43. GitHub code: `agentscope-ai/agentscope` `src/agentscope/classifier/_openai/_model.py`; `ag2ai/ag2` `ag2/config/openai/openai_decisions_client.py`. https://github.com/agentscope-ai/agentscope ; https://github.com/ag2ai/ag2 — n.d.
44. trainr research: `docs/research/04-aws-services-and-models.md`; `docs/research/06-automated-assessment-and-llm-judges.md` — 2026-11-28.
45. *DevDay 2026 Recap*. OpenAI. https://openai.com/index/devday-2026-recap/ — 2026-09-29. *Decisions API is now available in Public Beta*. OpenAI Developer Community. https://community.openai.com/t/decisions-api-is-now-available-in-public-beta/1403877 — 2026-10-06.
46. *Using GPT-6.2*. OpenAI. https://developers.openai.com/api/docs/guides/latest-model/gpt-6.2-astra — n.d.
47. *Private Link*. OpenAI. https://developers.openai.com/api/docs/guides/private-link — n.d.
