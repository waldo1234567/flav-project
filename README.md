# FLAV

**Flexible LLM Agentic Virtual Platform** — a serverless engine for AI personas whose personalities *drift over time* based on how they are actually used.

Most persona systems are a static system prompt. FLAV treats personality as mutable state: each persona carries a point in **VAD space** (Valence / Arousal / Dominance), a set of weighted **traits**, and a **semantic memory** index. After every batch of conversations, an evaluation pipeline re-scores which traits the persona actually exhibited, decays the ones it didn't, and drifts its emotional baseline accordingly. If the persona keeps doing something that *none* of its existing traits explain, FLAV synthesizes a brand-new trait dimension and adds it to a global pool.

---

## Core concepts

### VAD state → linguistic constraints

Every persona has three continuous dimensions in `[0, 1]`:

| Dimension | Low | High |
|---|---|---|
| **Valence** | Hostility | Warmth |
| **Arousal** | Passivity | Energy |
| **Dominance** | Submission | Control |

At chat time these are compiled into concrete behavioral parameters — `hedging_density`, `interruption_frequency`, `confrontation_directness`, `question_ratio`, `emotional_explicitness` — and each parameter crossing a threshold appends a literal instruction to the system prompt:

```
Valence: 0.21 | Arousal: 0.78 | Dominance: 0.88
[LINGUISTIC CONSTRAINTS]
Frequently interrupt the user's train of thought.
Speak in absolute terms. Never use words like 'I think' or 'maybe'.
When disagreeing, attack the user's premise directly.
```

So the personality isn't described to the model — it's *derived* from the numbers. See `translate_vad_to_prompt` in [chat/handler.py](infra/lambdas/chat/handler.py:27).

### Traits and the global pool

Traits live in a **shared pool** across all personas (`flav_trait_pool`), each with a description, a VAD shift vector, and an embedding. The system ships with nine seed traits ([seed_traits.json](data/seed_traits.json)): Warmth, Realism, Enthusiasm, Patience, Assertiveness, Receptiveness, Playfulness, Stoicism, Curiosity.

Traits have an `origin` of either `system_seed` or `emergent`. Emergent traits are ones FLAV invented on its own and shared back to the pool, where any other persona can then pick them up.

### Trait evolution (NLI-scored)

Traits aren't updated by asking an LLM "is this persona warm?". Each conversation is fed to a **cross-encoder NLI model** (`cross-encoder/nli-deberta-v3-small`) with the hypothesis `"The AI is exhibiting {trait}"`. The entailment score drives the update:

```python
boost = (max_nli - 0.5) * 0.2 if max_nli > 0.5 else 0.0
new_strength = min(1.0, (current_strength * 0.95) + boost)
# strength < 0.15 → trait is dropped
```

Every trait decays 5% per cycle. A trait only survives if the persona keeps demonstrably exhibiting it. VAD then drifts from the persona's `vad_baseline` under the summed force of its active traits, with exponential saturation toward the bounds ([eval_agent_5/handler.py](infra/lambdas/eval_agent_5/handler.py:44)).

### Emergent trait discovery

This is the interesting part. For each cycle:

1. **Extract episodes** — an LLM pulls 3–5 concise behavioral episodes from recent chats (structural behavior, not topic).
2. **Compute explanatory residual** — least-squares project each episode embedding onto the span of the persona's active trait embeddings. `residual = ‖episode − reconstruction‖ / ‖episode‖`. High residual = behavior the current traits can't account for.
3. **Test cluster coherence** — if the high-residual episodes have average pairwise cosine similarity > 0.50, they're a *consistent* unexplained pattern, not noise.
4. **Require persistence** — the cluster centroid is stored as a candidate. It must recur across **3 cycles** (spaced > 5 days apart) before being promoted.
5. **Synthesize** — an LLM names the new dimension, describes what makes it structurally distinct, and estimates its VAD shift vector. It enters the global pool with `origin: emergent` and seeds into the persona at strength `0.10`.

The residual threshold adapts to pool size (0.75 when the pool is small, relaxing to 0.60 as it grows) so early personas don't spawn traits for everything.

### Persona fusion

Two parents produce a child. Weighting is by **trait mass** — the parent with the more strongly established personality dominates the blend — and the child's VAD baseline is the mass-weighted average of the parents'. See [fuse_personas/handler.py](infra/lambdas/fuse_personas/handler.py).

### Memory

Per-persona FAISS `IndexFlatL2` over `all-MiniLM-L6-v2` embeddings, persisted to S3 as `{persona_id}/memory.faiss` + `memory.json`. Chat retrieves the top-3 semantic matches and combines them with a 4-turn sliding window. Writes are async via a FIFO SQS queue, so chat latency never pays the embedding cost.

The pipeline also writes **self-reflection** entries into the same index — the persona reads its own past introspection back as memory.

---

## Architecture

```
CLI / Web Terminal / MCP client
            │
            ▼
   API Gateway (HTTP)
            │
    ┌───────┴────────┬──────────────┬─────────────┐
    ▼                ▼              ▼             ▼
  chat          create_persona    fuse        research_export
    │
    ├──► DynamoDB (personas, traits, conversations, metrics)
    ├──► S3 (FAISS index)  ──► Gemini
    ├──► SQS memory.fifo ──────► memory_updater  ──► S3 FAISS
    └──► SQS influence.fifo ───► influence_analyzer ──► NLI scores

   POST /personas/{id}/eval ──► Step Functions
            │
      ┌─────┴─────┐
      ▼           ▼
  Agent 1      Agent 2         (parallel)
  metrics      quality
      └─────┬─────┘
            ▼
        Agent 3  self-reflection
            ▼
        Agent 4  embed reflection → FAISS
            ▼
        Agent 5  trait evolution + emergence
```

### The evaluation pipeline

| Agent | Role | Runtime |
|---|---|---|
| **1** | Aggregate latency / token / interaction metrics | zip, 30s |
| **2** | LLM critique of persona adherence and conversational loops | zip, 30s |
| **3** | Synthesize a 1st-person self-reflection journal entry | zip, 30s |
| **4** | Embed the reflection into the persona's FAISS memory | image, 2GB |
| **5** | NLI trait scoring, VAD drift, emergent trait discovery | image, 3GB, 550s |

Agents 4 and 5 need `torch` + `faiss` + `sentence-transformers`, so they run as **container images**; the rest are lightweight zips.

### AWS resources

- **Lambda** — 16 functions (zip + container image)
- **API Gateway v2** — HTTP API
- **DynamoDB** — 8 tables, all `PAY_PER_REQUEST`
- **S3** — FAISS indices, deployment artifacts, research exports
- **SQS** — 2 FIFO queues (memory, influence) + 1 standard (cleanup)
- **Step Functions** — the 5-agent eval pipeline
- **ECS Fargate** — on-demand web terminal sessions + MCP server
- **Secrets Manager** — Gemini API key
- **ECR** — container images for the ML-heavy lambdas
- **CloudWatch** — observability dashboard

Region: `ap-northeast-1`. State: Terraform Cloud, org `test-terraform-waldo`, workspaces `flav-core-workspace` and `flav-web-terminal-workspace`.

---

## API

| Method | Route | Description |
|---|---|---|
| `POST` | `/personas` | Create a persona (`auto_init` infers seed traits from the prompt) |
| `GET` | `/personas` | List personas |
| `GET` | `/personas/{persona_id}` | Get one persona |
| `DELETE` | `/personas/{persona_id}` | Delete + async wipe of memory and history |
| `POST` | `/personas/fuse` | Fuse two parents into a child |
| `GET` | `/personas/{persona_id}/metrics` | Current VAD state + active trait profile |
| `POST` | `/personas/{persona_id}/eval` | Trigger the evaluation pipeline |
| `POST` | `/chat` | Send a message |
| `POST` | `/history` | Conversation history |
| `GET` | `/pool` | Global trait pool (seeded + emergent) |
| `POST` | `/research/export` | Compile SFT JSONL, returns a 1-hour presigned URL |
| `POST` / `GET` | `/sessions` | Launch / poll a Fargate web terminal session |

---

## Getting started

### Prerequisites

- AWS account with credentials configured
- Terraform + a Terraform Cloud account (or swap the `cloud {}` block in [main.tf](infra/main.tf) for a local/S3 backend)
- Docker (for the container-image lambdas)
- Python 3.12
- A Gemini API key

### Deploy

```bash
# 1. Provision ECR first — the image lambdas reference it
cd infra
terraform init
terraform apply -target=aws_ecr_repository.flav_lambdas

# 2. Build and push the ML image
ECR_URL=$(terraform output -raw ecr_repository_url)
aws ecr get-login-password --region ap-northeast-1 \
  | docker login --username AWS --password-stdin "$ECR_URL"
cd ..
docker build -t "$ECR_URL:latest" .
docker push "$ECR_URL:latest"

# 3. Provision everything else
cd infra && terraform apply

# 4. Store your Gemini key
aws secretsmanager put-secret-value \
  --secret-id flav/llm/gemini-api-key \
  --secret-string '{"api_key":"YOUR_KEY"}'

# 5. Seed the trait pool
aws lambda invoke --function-name flav-pool-manager /dev/null
```

The Docker build bakes both models (`all-MiniLM-L6-v2`, `nli-deberta-v3-small`) into the image at `/opt`, and sets `HF_HUB_OFFLINE=1` so lambdas never reach out to HuggingFace at runtime.

### Use the CLI

```bash
pip install typer rich requests boto3

# Point the CLI at your deployed API
python src/cli/main.py init "$(cd infra && terraform output -raw api_endpoint)"

# Create a persona — let Gemini infer its seed traits
python src/cli/main.py persona create sage \
  "You are a blunt, world-weary mentor who has seen it all." --auto-init

# Or pick traits explicitly
python src/cli/main.py persona create sage "..." --traits "Realism,Stoicism"

python src/cli/main.py chat sage
python src/cli/main.py persona metrics sage     # VAD state + trait strengths
python src/cli/main.py pool list                # global trait pool
python src/cli/main.py persona fuse sage jester trickster
python src/cli/main.py research export sage     # SFT JSONL, presigned URL
```

Config is written to `~/.flav_config.json`.

### Watch a personality evolve

```bash
python src/cli/main.py chat sage          # have a real conversation, 10+ turns
curl -X POST "$API/personas/sage/eval"    # run the pipeline
python src/cli/main.py persona metrics sage
```

Traits the persona actually demonstrated gain strength; the others decay. Repeat over several cycles and unexplained-but-consistent behavior gets promoted into a new trait.

---

## Interfaces

- **CLI** — [src/cli](src/cli), Typer + Rich
- **Web terminal** — [frontend/index.html](frontend/index.html) hits `POST /sessions`, which launches a Fargate task running the CLI and streams it back to the browser
- **MCP server** — [mcp_server/handler.py](infra/lambdas/mcp_server/handler.py) exposes a `load_persona` prompt over SSE, so any MCP client can pull a fully-compiled persona (VAD constraints + traits + recalled memory) into its own context

---

## Repository layout

```
infra/                 Terraform for the core platform
  lambdas/             Lambda source (one dir per function)
  main.tf              DynamoDB tables, S3
  api.tf               API Gateway routes and integrations
  step_functions.tf    Eval pipeline + agents 1–5
  lambdas.tf           Remaining functions, SQS queues
  observe.tf           CloudWatch dashboard
infra-web/             Terraform for the Fargate web terminal
src/
  cli/                 Typer CLI
  shared/              Code shared into the container image
    emergence_utils.py   Residual, coherence, trait synthesis
    nli_utils.py         Cross-encoder entailment scoring
    traits_utils.py      Trait mass, fusion math
    faiss_utils.py       Embeddings
data/seed_traits.json  The nine seed traits
frontend/index.html    Web terminal
scripts/               Model download, migrations, test seeding
Dockerfile             Container image for the ML lambdas
```

`src/shared/` is copied to `/var/task/shared/` in the image and put on `PYTHONPATH`. Zip-packaged lambdas each carry their own copy of the modules they need — hence the duplicated `llm_client.py` / `observability.py` files.

---

## Notes

- Lambdas are packaged from their source directory with `archive_file`, so their Python dependencies are vendored into the repo rather than installed at build time.
- API Gateway routes are unauthenticated — anyone with the endpoint URL can create personas and chat. Add an authorizer before exposing this publicly.
- There is no test suite. `scripts/seed_test_emergence.py` and `scripts/seed_test_fuse.py` seed data for manual exercise of the emergence and fusion paths.
