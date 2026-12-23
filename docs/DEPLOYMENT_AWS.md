# Saarthi — AWS deployment and Amazon Bedrock plan

**Status:** plan, 2026-12-02. Nothing here is built yet. The work is in Wave 8 of [`plan/waves.md`](plan/waves.md); progress is ticked in [`../TRACKER.md`](../TRACKER.md). Wave 7 (workflow-integrity fixes) comes first, because several of its stories (Alembic baseline, CI coverage, payment webhook) are prerequisites for a safe production deploy.

**Decisions this document needs from the owner** are in [§10](#10-open-decisions). Prices are rough on-demand figures for planning only. Check them in the AWS Pricing Calculator for your region before you commit.

---

## 1. Recommendation in one paragraph

Run Saarthi on **EC2, not Lambda**. Start with one EC2 instance running three containers (API, document worker, Next.js) behind an Application Load Balancer. Use these managed services around it:

- RDS PostgreSQL, with pgvector replacing ChromaDB
- ElastiCache Redis
- S3 for uploaded documents
- Amazon Bedrock for document OCR/extraction, chat answers and embeddings
- Secrets Manager
- CloudWatch

All of it lives in one region, Mumbai (`ap-south-1`) if Bedrock offers the chosen models there. When traffic needs a second instance, move to an Auto Scaling group (or ECS) with no code change. Wave 8 makes the app multi-instance-safe first.

**No domain yet?** Host the frontend on Vercel (free `*.vercel.app` HTTPS) and put the backend behind CloudFront (free `*.cloudfront.net` HTTPS with WebSockets). This setup is described in [§3.1](#31-variant-no-domain-frontend-on-vercel-backend-behind-cloudfront).

---

## 2. EC2 vs Lambda

| Concern | Saarthi today | EC2 (containers) | Lambda |
|---|---|---|---|
| Realtime | Socket.IO (`app/socket/manager.py`) for notifications, messaging and job progress | Works as is behind an ALB, which supports WebSockets | No persistent connections. The socket layer must be rewritten for API Gateway WebSocket APIs plus a connection table |
| Background work | In-process document worker, task-sweep loop, model warm-up in `lifespan` (`app/main.py`) | Runs as a long-lived worker container | Nothing runs between invocations. Needs SQS, EventBridge schedules and a rewrite of the worker contract (ADR-05) |
| Request duration | Sync `/process-ocr` and chat can exceed 30 s | No limit at the ALB (idle timeout configurable) | The API Gateway integration timeout (~29–30 s) cuts long requests |
| Dependencies | `paddlepaddle` + `paddleocr` (Tier 2), PyMuPDF, OpenCV | Normal Docker image | Multi-GB container image and slow cold starts on the OCR path |
| Database | asyncpg pool of 20+10 per process | One pool per container | One pool per concurrent invocation. Needs RDS Proxy to avoid exhausting connections |
| Cost at this scale | One college, spiky in admission season | Predictable, about $75–100/month for compute | Cheaper only at very low, bursty traffic |
| Effort | — | Low: package what exists | High: re-architecture of sockets, worker and startup |

**Verdict:** EC2 is the right choice. Lambda would turn a deploy into a rewrite.

**Where Lambda can help later (optional, Stage 3):** once Tier 1 extraction is a Bedrock call (I/O-bound and spiky), the document worker could become an SQS-triggered Lambda. That is an optimisation, not a launch requirement.

---

## 3. Target architecture

```
                         Route 53  (saarthi.<college>.in)
                              │
                     CloudFront (optional, static assets)
                              │
                 ┌────────────▼─────────────┐   ACM TLS cert, HTTP→HTTPS
                 │ Application Load Balancer│   AWS WAF (managed rule set)
                 └──┬──────────────┬────────┘
       /api/*, /socket.io/*   (sticky)  │  default
                    │                   │
   ┌────────────────▼───────────────────▼───────────── private subnets ─┐
   │  EC2 (Stage 1: 1 instance; Stage 2: Auto Scaling group)            │
   │   ├─ backend   : uvicorn app.main:app      :8000                   │
   │   ├─ worker    : python -m app.worker      (document jobs, sweeps) │
   │   └─ frontend  : next start (standalone)   :3000                   │
   │        │ IAM instance role (no static AWS keys)                    │
   └────────┼───────────────────────────────────────────────────────────┘
            │
   ┌────────┼──────────────┬──────────────────┬──────────────────┬───────────────┐
   ▼        ▼              ▼                  ▼                  ▼               ▼
 RDS PostgreSQL 16   ElastiCache Redis   S3 (documents,      Amazon Bedrock    Secrets Manager
 + pgvector          (cache, rate limit, SSE-KMS, private,   Claude: OCR +     CloudWatch Logs
 (app data + RAG     Socket.IO adapter)  presigned GETs)     chat; Titan v2:   + alarms, Sentry
  vectors)                                                   embeddings
```

**Network:**
- One VPC across 2 Availability Zones.
- Public subnets hold only the ALB (and a NAT gateway, if used).
- EC2, RDS and Redis live in private subnets.
- Add VPC endpoints for S3 (gateway endpoint, free), and for Bedrock runtime, ECR, Secrets Manager, CloudWatch Logs and SSM (interface endpoints). Traffic to Bedrock and S3 then never leaves AWS, and you can skip the NAT gateway.

### 3.1 Variant: no domain (frontend on Vercel, backend behind CloudFront)

Use this variant while the college has no domain. It needs no DNS and no certificate work, and every URL is HTTPS.

```
Browser ──► https://<project>.vercel.app        Next.js on Vercel (free HTTPS)
   │
   └──► https://dxxxx.cloudfront.net            REST + Socket.IO (free HTTPS, WebSockets)
             └─► EC2 + Elastic IP               backend + worker containers (port 8000)
                    ├─ RDS, ElastiCache, S3
                    └─ Bedrock (instance role)
```

**Why the backend still needs its own HTTPS URL:**
- Browsers block an HTTPS page from calling an `http://` API.
- Socket.IO connects straight to the backend (`frontend/lib/socket.js` reads `NEXT_PUBLIC_SOCKET_URL`), and Vercel cannot proxy WebSockets. So routing the API through Vercel's `/api` rewrite is not an option.
- An ALB's default name (`*.elb.amazonaws.com`) cannot get an ACM certificate.
- CloudFront's default `*.cloudfront.net` name comes with HTTPS and supports WebSockets.

**Auth works across the two hosts as is.** The frontend sends Bearer tokens from `localStorage` (`frontend/lib/api.js`), not cookies, so separate frontend and backend hosts cause no cookie or third-party-cookie problems.

**AWS setup** (replaces the ALB, ACM, WAF-on-ALB and Route 53 steps in §7.1):

1. **EC2 with an Elastic IP**, so its public DNS name never changes. The backend listens on 8000.
   - Security group: allow 8000 **only** from the AWS-managed prefix list `com.amazonaws.global.cloudfront.origin-facing`.
   - SSH stays closed; use SSM Session Manager.
2. **CloudFront distribution:**
   - **Origin:** the EC2 public DNS name (`ec2-…compute.amazonaws.com`), HTTP on port 8000. Add a secret custom header, for example `X-Origin-Verify`, and have the backend or nginx reject requests without it.
   - **Behaviours `/api/*`, `/socket.io/*`, `/health/*`:**
     - cache policy `CachingDisabled`;
     - origin request policy `AllViewer` (forwards `Authorization`, query strings and the WebSocket upgrade headers);
     - allowed methods `GET, HEAD, OPTIONS, PUT, POST, PATCH, DELETE`;
     - viewer protocol policy "Redirect HTTP to HTTPS".
   - **Origin response timeout:** raise it from 30 s to 60 s. The keep-alive timeout stays at the default.
   - Optionally attach WAF to the distribution, instead of to an ALB.
3. **Cost:** the ALB (about $20–25/month) is not needed. CloudFront is pay-per-use and small at this traffic level.

**Vercel setup:**

1. Import the repository and set the root directory to `frontend/`. The framework preset is Next.js.
2. Set these environment variables for Production. Both are read at build time, so redeploy after changing them:
   - `NEXT_PUBLIC_API_URL=https://dxxxx.cloudfront.net/api/v1`
   - `NEXT_PUBLIC_SOCKET_URL=https://dxxxx.cloudfront.net`
3. Set the function region to Mumbai (`bom1`), so server-side calls to the backend stay in India.
4. **Plan:** Hobby is for non-commercial use only. A college admissions system will likely need **Pro**; check Vercel's current terms.

**Backend configuration changes:**

| Setting | Value | Why |
|---|---|---|
| `CORS_ORIGINS` | `https://<project>.vercel.app` | The REST CORS check, Socket.IO CORS and the Origin check on state-changing requests all use this list |
| `TRUSTED_PROXIES` / client-IP source | CloudFront ranges, or read `CloudFront-Viewer-Address` | Without it, the rate limiter sees every user as a CloudFront IP and throttles them together |
| Razorpay webhook URL | `https://dxxxx.cloudfront.net/api/v1/payment/webhook` | Webhooks need a public HTTPS URL |

**Code change needed (W8-14):**
- `frontend/next.config.mjs` hardcodes the `/api/v1` rewrite to `http://localhost:8000`. Make the destination read an environment variable (for example `BACKEND_ORIGIN`), or drop the rewrite in production builds, so nothing on Vercel silently points at localhost.
- Optionally allow Vercel preview URLs through a CORS origin regex. Until then, test only on the fixed production URL, because preview deployments get random hostnames that CORS will block.

**Limits of this variant:**
- **Unprofessional URLs.** `vercel.app` and `cloudfront.net` addresses look unofficial to students.
- **Razorpay activation.** Live-mode activation asks for a website URL; confirm with Razorpay that a `vercel.app` address is accepted.
- **No high availability.** A single EC2 origin has no failover; move to the ALB + Auto Scaling setup in §8 for that.
- **Later move to a domain is config-only.** A domain costs about ₹800–1,000/year. Add `saarthi.<college>.in` in Vercel and an alternate domain name (with an ACM certificate in `us-east-1`) on the CloudFront distribution as `api.saarthi.<college>.in`. Then update the two `NEXT_PUBLIC_*` variables, `CORS_ORIGINS` and the Razorpay webhook. No rebuild of the architecture is needed.

**Why not another cloud for the backend?** Render, Railway and Fly.io also give a free HTTPS subdomain with WebSockets. However, PaddleOCR needs 4–8 GB of RAM, which is a paid tier there anyway. Calling Bedrock from outside AWS also needs long-lived IAM access keys instead of the EC2 instance role. Staying on AWS keeps credentials keyless and traffic to Bedrock inside AWS.

---

## 4. Services, sizing and rough cost

| Service | Stage 1 size | Purpose | Approx. USD/month |
|---|---|---|---|
| EC2 | 1 × `m7i.large` (2 vCPU, 8 GB). PaddleOCR needs the RAM | API, worker and frontend containers | 75–90 |
| EBS | 30 GB gp3 | OS, images, temp files | 3 |
| ALB | 1 | TLS, routing, WebSockets | 20–25 + usage |
| RDS PostgreSQL 16 | `db.t4g.medium`, 50 GB gp3. Single-AZ for staging, **Multi-AZ for production** | Data, pgvector, audit | 55–70 (single-AZ); about 2× Multi-AZ |
| ElastiCache Redis | `cache.t4g.micro` | Cache, rate limiter, Socket.IO pub/sub | 12–15 |
| S3 | < 50 GB | Documents, receipts | < 2 |
| Bedrock | pay per token | OCR, chat, embeddings | see §5.7 |
| Secrets Manager | about 8 secrets | DB URL, JWT, Razorpay, Sentry | about 4 |
| CloudWatch | logs + about 10 alarms | Observability | 5–15 |
| VPC interface endpoints | 4–6 × 2 AZ | Private AWS access, no NAT | 40–80 (or a NAT gateway at about 35 + data) |
| WAF | 1 web ACL + managed rules | Basic protection | 10–15 |
| ECR | 2 repos | Images | < 2 |

**Total infrastructure:** roughly **$250–350/month** for production (Multi-AZ RDS), plus Bedrock usage. A single-AZ staging stack is about half that, and you can stop it outside the admission season.

---

## 5. Amazon Bedrock plan

### 5.1 What changes

| Area | Today | With Bedrock |
|---|---|---|
| Document Tier 0 | PyMuPDF text layer | **Unchanged** |
| Document Tier 1 | GLM-OCR (Ollama) → classifier → Qwen 2.5 structuring: 3 steps, about 2 × 120 s timeouts | **One Claude vision call** on Bedrock. The image or PDF goes in, and schema-valid JSON comes out through structured outputs, including a `documentMatch` check against the slot the student uploaded into |
| Document Tier 2 | PaddleOCR + Qwen 2.5 (Ollama) | PaddleOCR + the existing regex extractors (`paddle_regex_extractor.py`). It runs offline, with no Ollama, and is used when Bedrock is unavailable, refuses, or returns too few fields |
| Chatbot FAQ | Deterministic: returns the stored answer text from Chroma, with no generation (ADR-08) | Retrieve from pgvector, then Claude writes an answer **grounded only in the retrieved entries**, with source IDs, streamed over SSE. The "not found" fallback stays when nothing passes the relevance floor |
| Chat routing | Regex supervisor | **Unchanged.** It is cheap, testable and deterministic |
| Admission form assistant | Qwen 2.5 extractor, 4 s timeout, cold model | Claude structured output restricted to the allowed fields, run after regex: regex first, Claude only when the active slot is still empty |
| Embeddings | `nomic-embed-text` (Ollama) + ChromaDB on local disk | Amazon Titan Text Embeddings V2 (1024 dimensions) stored in **pgvector on RDS**, so the Chroma directory goes away |
| Local dev / CI | Ollama required | `LLM_PROVIDER=ollama` stays for offline dev. CI uses a stub provider, with no AWS calls |

> **Frozen-rule impact.** CLAUDE.md hard rule 3 freezes the tier order and the engine labels `GLM-OCR + Qwen 2.5` and `PaddleOCR + Qwen 2.5`. Tier 0 → Tier 1 → Tier 2 order and the key-casing rule for flat→nested mapping stay. The Tier 1 and Tier 2 **engines and labels change**. The proposed labels are `Claude (Bedrock)` and `PaddleOCR + regex`. This is decision **D-005** in `TRACKER.md` §5.3. W8-02 and W8-03 must not start until the owner signs off and hard rule 3 is amended in the same commit.

### 5.2 Model choice

Every model ID comes from one setting, so changing models is a config change, not a code change.

| Use | Setting | Default | Notes |
|---|---|---|---|
| Document OCR + extraction | `BEDROCK_OCR_MODEL` | `anthropic.claude-opus-5-5` | Accuracy on scanned Indian marksheets, leaving certificates and Aadhaar cards matters most. Start at `effort: "low"` and raise to `medium` only if the eval set shows a gain. On Opus 5.5 thinking cannot be turned off; effort is the control |
| Chat answers | `BEDROCK_CHAT_MODEL` | `anthropic.claude-opus-5-5` | `effort: "low"` for chat. `anthropic.claude-sonnet-5-5` or `anthropic.claude-haiku-5-5` are cheaper options. Switching is the owner's cost/quality call, measured on the chat eval (W8-04) |
| Form assistant extraction | `BEDROCK_ASSISTANT_MODEL` | same as chat | Short structured outputs |
| Embeddings | `BEDROCK_EMBED_MODEL` | `amazon.titan-embed-text-v2:0` | Changing it later means re-embedding |

Before launch:
- Enable model access for these models in the Bedrock console.
- Confirm they are offered in the chosen region on the Bedrock Messages ("Mantle") endpoint.
- Request higher token-per-minute quotas for admission season.

### 5.3 Client and credentials

- Use the official `anthropic` Python SDK's Bedrock client, not raw HTTP and not an OpenAI-compatible shim.
- Credentials come from the **EC2 instance role** through the default AWS credential chain, so there are no AWS keys in `.env`.
- The IAM policy allows `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream` on the specific model ARNs only.

```python
# backend/app/services/llm/bedrock.py  (sketch; W8-01)
from anthropic import AnthropicBedrockMantle

_client = AnthropicBedrockMantle(aws_region=settings.AWS_REGION)  # one shared client

def extract_document(image_block: dict, doc_type: str, schema: dict) -> dict:
    resp = _client.messages.create(
        model=settings.BEDROCK_OCR_MODEL,          # "anthropic.claude-opus-5-5"
        max_tokens=8000,
        system=EXTRACTION_SYSTEM_PROMPT,            # static → cacheable
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": schema},
        },
        messages=[{"role": "user", "content": [
            image_block,                             # {"type": "image", ...} or {"type": "document", ...} for PDFs
            {"type": "text", "text": f"Expected document type: {doc_type}. Extract every field you can read; use null when unreadable."},
        ]}],
    )
    if resp.stop_reason == "refusal":
        raise TierFailed("REFUSED")                  # → Tier 2; Bedrock has no server-side fallbacks
    if resp.stop_reason == "max_tokens":
        raise TierFailed("TRUNCATED")
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)
```

- **Sync vs async:** the worker already runs extraction in `asyncio.to_thread`, so a sync client is fine there. For async request handlers (chat), confirm the SDK's async Bedrock client before using it, or call the sync client in a thread.
- **Retries:** the SDK retries 429, 5xx and connection errors (`max_retries`, default 2). Set an explicit `timeout`. Throttling shows up as 429, so log it and alarm on it.
- **Refusals:** Bedrock has no server-side `fallbacks` parameter. Always check `stop_reason` before reading content. A refusal on a document falls through to Tier 2. A refusal in chat returns the standard "please contact the admissions office" reply.

### 5.4 Document pipeline with Bedrock (Tier 1 design)

1. **Pre-process:**
   - apply `ImageOps.exif_transpose`, which fixes sideways phone photos;
   - for PDFs, send the PDF itself (PDF input is supported) or render only the pages needed;
   - downscale large images so the long edge is about 1,500–2,000 px;
   - render once and share the result with Tier 2.
2. **One call per document**, with a JSON schema built from `services/extraction/extraction_schemas.py` for the **expected** type (the slot the student uploaded into). The schema adds `detectedType` and `documentMatch`, so the type-mismatch check comes from the same call. This removes the separate classifier step and the "Aadhaar first on any 12-digit number" bug.
3. **The output goes through the existing** `_to_schema` → `normalize_fields` → `validate_*` → `compute_confidence` → `_make_result`. The key-casing rule still applies.
4. **Accept Tier 1** only if the filled-field count (excluding `documentType`) meets the per-type minimum (the W7 gate). Otherwise record the reason and fall to Tier 2.
5. **Record per-tier attempts** (`tier`, `engine`, `model`, `outcome`, `reason`, `ms`, input/output tokens) in `result_summary`, for cost tracking and debugging.
6. **Prompt caching:** keep the system prompt and schema stable and byte-identical (sorted JSON), so repeated documents of the same type reuse the cache.

**Switch-over gate (W8-02):** build an eval set with the 5 made-up scans from `backend/tests/quantitative/sample_docs.py`, at least one born-digital PDF, and real anonymised samples covering each document type and 2 phone-photo orientations. Bedrock Tier 1 must match or beat the current pipeline's field accuracy on it before `LLM_PROVIDER=bedrock` becomes the production default.

### 5.5 Chatbot with Bedrock

- Routing stays regex-based (`agents/supervisor.py`).
- **FAQ path:**
  1. Embed the question (Titan v2) and query pgvector for the top 5 entries.
  2. Drop anything below `RAG_MIN_RELEVANCE_SCORE`.
  3. If nothing is left, return the existing "not found" reply with **no** generation.
  4. Otherwise Claude answers **only** from those entries and cites their IDs. The system prompt says to say "I don't know" when the entries don't cover the question.
- **Streaming:** add `POST /chat/stream` (SSE). The frontend renders tokens as they arrive, and the existing JSON endpoint stays for tests.
- **History:** send the last N turns from the session, bounded by tokens. The current chat is stateless per message, so this is new and stays bounded.
- **Safety:**
  - User text and retrieved text are untrusted. They go in user content, never in the system prompt.
  - Claude has no tools in chat.
  - Assistant field writes are validated against the allowed-field list (as today).
  - Amazon Bedrock Guardrails can be added for off-topic or PII filtering if required.
- **Admission assistant:** regex first; Claude structured output only when the active slot is still empty. The output is restricted to `ALLOWED_FIELDS` and validated by `_validate_and_sanitize_fields`.

### 5.6 Data protection (DPDP)

- Aadhaar images, marksheets and personal details are sent to Bedrock for extraction. Keep inference in an Indian region if the models are available there. If they are not, the owner must explicitly approve the region and record it in `TRACKER.md` §5.3.
- AWS states that Bedrock does not use customer prompts or outputs to train models. Have whoever is responsible for compliance confirm this against the current AWS data-privacy terms.
- Keep A-40: mask Aadhaar in stored OCR text and extracted payloads, and keep the logging redaction filter. Remove the raw OCR `print` calls (a W7 story).
- Encryption:
  - S3 uses SSE-KMS with Block Public Access on, and documents are served only through short-lived presigned URLs after the existing ownership or mentor-assignment check;
  - RDS storage is encrypted, backups are encrypted and PITR is on.
- **Retention:** add an S3 lifecycle rule and a documented policy. The deletion job itself stays a later programme (A-40).

### 5.7 Bedrock cost estimate

Rough token counts per call:
- **Document:** about 1.5–2.5k input tokens (image plus prompt and schema, partly cached) and about 0.5–1k output tokens.
- **Chat answer:** about 1.5k input (system prompt, 5 entries, history) and about 300 output.
- **Embedding:** negligible.

| Volume (one admission season) | Documents | Chat turns |
|---|---|---|
| 2,000 students × ~6 documents | ~12,000 calls | — |
| 2,000 students × ~20 questions | — | ~40,000 calls |

Multiply these by the current **Bedrock** per-token prices for the chosen models. Bedrock pricing is separate from Anthropic's first-party price list. As a sense of scale, at first-party Opus 5.5 rates ($4 input / $20 output per million tokens), one document costs about 2–3 cents and one chat answer about 1 cent. Every call logs its token usage, so you can measure real cost on staging (W8-13) instead of relying on this estimate.

---

## 6. Code changes required (Wave 8 stories)

| Story | Change |
|---|---|
| W8-01 | `services/llm/` provider layer (`ollama` / `bedrock` / `stub`), settings, IAM-based client, timeouts, refusal and throttling handling, token logging |
| W8-02 | Bedrock Tier 1 extraction plus the eval harness and switch-over gate (needs D-005) |
| W8-03 | Tier 2 = PaddleOCR + regex, with no Ollama (needs D-005) |
| W8-04 | Grounded chat generation, `/chat/stream` SSE plus frontend streaming, assistant on Bedrock |
| W8-05 | Titan v2 embeddings + pgvector (Alembic `CREATE EXTENSION IF NOT EXISTS vector`), re-embed job, remove ChromaDB |
| W8-06 | Storage abstraction (`local` / `s3`), streaming multipart upload, presigned downloads, worker reads from S3, migration script for existing files |
| W8-07 | Multi-instance safety: Socket.IO `AsyncRedisManager`, RAG cache in Redis, seed under an advisory lock or as a one-off task, separate `app.worker` entrypoint |
| W8-08 | Production Dockerfiles (backend without Tesseract/Ollama; Next.js `output: "standalone"` with `NEXT_PUBLIC_API_URL` as a build arg), `docker-compose.prod.yml`, fix the dev compose model list |
| W8-09 | Infrastructure as code for everything in §3/§4 |
| W8-10 | CD pipeline (GitHub Actions OIDC → ECR → migrate → deploy → smoke → rollback) |
| W8-11 | Production config and security: Secrets Manager, ALB proxy settings, live Razorpay keys + webhook, WAF, Sentry |
| W8-12 | Data protection: region decision, encryption, S3 lifecycle, backup/PITR, restore drill |
| W8-13 | Staging load and cost test, plus the operations runbook |
| W8-14 | No-domain hosting (§3.1): env-driven `next.config.mjs` rewrite, Vercel project and env vars, CloudFront distribution in front of the backend, origin lock (prefix list + secret header), CloudFront-aware client IP for the rate limiter |

---

## 7. Step-by-step deployment

### 7.0 Prerequisites (once)

1. **AWS account and access:** an AWS account with an admin user that has MFA, plus IAM Identity Center users for the team. Set a billing alarm (for example, $400/month).
2. **Region and models:** choose the region (default `ap-south-1`). In the Bedrock console, enable access to the Claude and Titan models and file quota increases.
3. **Domain:** register or point the domain in Route 53, and request an ACM certificate for `saarthi.<domain>`.
4. **Razorpay:** create **live** keys and register the webhook URL `https://saarthi.<domain>/api/v1/payment/webhook` (W7 builds the endpoint). Rotate the test keys that leaked into git history.
5. **Code readiness:** Wave 7 is complete. In particular, `alembic upgrade head` must build an empty database (W7-01).

### 7.1 Infrastructure (W8-09)

1. Bootstrap IaC state: an S3 bucket plus a DynamoDB lock table if you use Terraform, or `cdk bootstrap` if you use AWS CDK.
2. **Network:** a VPC across 2 AZs with public and private subnets, the S3 gateway endpoint, and interface endpoints for `bedrock-runtime`, ECR (api + dkr), Secrets Manager, CloudWatch Logs and SSM.
3. **Security groups:**
   - ALB: 443 from the internet.
   - EC2: 8000 and 3000 from the ALB only.
   - RDS: 5432 from EC2 only.
   - Redis: 6379 from EC2 only.
4. **RDS PostgreSQL 16:**
   - encrypted, Multi-AZ in production;
   - backups 14 days, PITR on, deletion protection on;
   - create database `saarthi` and an app user with no superuser rights;
   - `CREATE EXTENSION IF NOT EXISTS vector` runs through the Alembic migration.
5. **ElastiCache Redis:** single node to start, with in-transit encryption.
6. **S3** bucket `saarthi-<env>-documents`: Block Public Access, SSE-KMS, versioning, a lifecycle rule, and access logging.
7. **ECR** repos `saarthi-backend` and `saarthi-frontend`, with scan-on-push.
8. **IAM instance role:**
   - S3 read/write on the documents bucket only;
   - `bedrock:InvokeModel*` on the chosen model ARNs;
   - read access to the `saarthi/<env>/*` secrets;
   - ECR pull;
   - CloudWatch Logs;
   - SSM managed-instance core.
9. **EC2 launch template:**
   - Amazon Linux 2023, `m7i.large`, 30 GB gp3, IMDSv2 required, no SSH (use SSM Session Manager);
   - user data installs Docker and the Compose plugin, writes `docker-compose.prod.yml`, pulls the images and starts the stack.
10. **ALB:**
    - Listener 443 with the ACM certificate; port 80 redirects to 443.
    - Target groups: `backend` on :8000, health check `GET /health/live` (root path, no `/api/v1` prefix; it does no I/O), **stickiness on** for Socket.IO polling. `frontend` on :3000.
    - Rules: `/api/*` and `/socket.io/*` go to `backend`; everything else goes to `frontend`.
    - Idle timeout 120 s.
11. **WAF:** attach the AWS managed common rule set and a rate-based rule to the ALB.
12. **Route 53:** an alias record to the ALB (or to CloudFront, if you use it).

### 7.2 Secrets and configuration (W8-11)

Store these in Secrets Manager under `saarthi/<env>/…`:
- `DATABASE_URL` (asyncpg URL to RDS)
- `REDIS_URL`
- `JWT_SECRET_KEY` (fresh, at least 32 characters)
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`
- `SENTRY_DSN`

Set these as plain configuration:
- `APP_ENV=production`
- `LLM_PROVIDER=bedrock`
- `AWS_REGION`
- `BEDROCK_*_MODEL`
- `STORAGE_BACKEND=s3` and `S3_BUCKET`
- `CORS_ORIGINS=https://saarthi.<domain>`
- `TRUSTED_PROXIES`, set to the VPC CIDR so `X-Forwarded-For` from the ALB is trusted
- `RAZORPAY_TEST_MODE=false`, `PAYMENT_DEMO_MODE=false`, `ALLOW_DEV_TOKEN=false`
- `LOG_FORMAT=json`

The existing production validator refuses to start on unsafe values; keep it.

### 7.3 First release (staging, then production)

1. CI builds and pushes `saarthi-backend:<git-sha>` and `saarthi-frontend:<git-sha>` to ECR.
2. **Migrate:** run `alembic upgrade head` as a one-off container through SSM Run Command, before any new code takes traffic.
3. **Seed once:** run `python -m app.seed`, which creates the tasks, the admin account and the knowledge base. **Never** run `app.dev_seed` outside development. Then create the first sysadmin through the documented bootstrap command, and change the seeded admin password immediately.
4. **Embed the knowledge base** (W8-05 job) and check that `/chat/health` reports `rag_retrieval` as healthy.
5. **Deploy:** `docker compose pull && docker compose up -d` through SSM, then wait for the ALB targets to report healthy.
6. **Smoke test:**
   - `/health/ready`;
   - log in as each role;
   - upload a document and watch the job complete over the socket;
   - one chat question streams a cited answer;
   - Razorpay test payment and webhook on staging only.
7. **Production cut-over:** repeat steps 1–6 against production with live Razorpay keys, then run one real ₹1 test payment and refund it.

### 7.4 Continuous delivery (W8-10)

- GitHub Actions authenticates to AWS with **OIDC**, so no long-lived AWS keys are stored in GitHub.
- On merge to `main`, the pipeline runs: CI (lint, full tests) → build images → push to ECR → deploy to **staging** → smoke tests.
- A manual approval promotes the same image tags to **production**.
- Deploy order: migrate (one-off), then roll the containers. Migrations must be backward-compatible with the previous release (expand, then contract).
- **Rollback:** redeploy the previous image tag. Database rollback is a forward fix, not `alembic downgrade` in production.

---

## 8. Operations

**Logs:** containers use the `awslogs` driver into one log group per environment, retained 30 days. The JSON logs already redact tokens and Aadhaar numbers.

**Alarms (CloudWatch → SNS email or Slack):**
- ALB 5xx rate, or target unhealthy, for more than 2 minutes
- p95 latency above SLA (`docs/PERF_LOG.md` targets)
- EC2 CPU or memory above 80% for 10 minutes; disk above 80%
- RDS CPU, free storage, connection count, replica lag
- Redis memory and evictions
- App metrics:
  - Bedrock throttles and errors per minute;
  - document jobs stuck in RUNNING beyond the lease;
  - failed jobs per hour;
  - payments CREATED for more than 30 minutes (the reconcile job's output)

**Errors:** Sentry, with the existing PII scrubbing.

**Backups and DR:**
- RDS automated backups and PITR, plus a manual snapshot before each migration.
- S3 versioning.
- A **restore drill** in staging before go-live (W8-12): restore the RDS snapshot, point staging at it, and verify logins and documents.

**Scaling path:**

| Stage | When | Change |
|---|---|---|
| 1 | Launch | 1 × EC2 running 3 containers |
| 2 | CPU above 60% sustained, or HA needed in admission season | Auto Scaling group of 2+ for API and frontend (sticky ALB, Redis Socket.IO adapter from W8-07), plus **one** worker instance until a broker replaces leases |
| 3 | Larger scale, less ops | ECS on Fargate services (api, worker, frontend), or the worker on SQS + Lambda |

**Runbook (W8-13)** covers: deploy, rollback, restore, rotate secrets (JWT, Razorpay, DB), scale up and down, Bedrock quota or outage (Tier 2 keeps extraction working, and chat falls back to stored answers), and a stuck-jobs procedure.

---

## 9. What stays the same

- Two-step document verification (hard rule 2): Bedrock extraction never sets `VERIFIED`.
- Server-authoritative money: rupees in payloads, paise only at Razorpay.
- Centralised authorization: every new endpoint has a guard and an ownership check, including `/chat/stream`, the presigned-URL route and the webhook (which uses signature verification instead of a user guard).
- Bounded lists and query budgets. The query-budget suite stays green.

---

## 10. Open decisions

| ID | Decision | Recommendation | Blocks |
|---|---|---|---|
| D-005 | Replace the Ollama-based Tier 1 and Tier 2 engines with Bedrock Claude and PaddleOCR + regex; new engine labels; amend CLAUDE.md hard rule 3 | Approve after the W8-02 eval gate passes | W8-02, W8-03 |
| D-006 | EC2 (containers) instead of Lambda | Approve (§2) | W8-08, W8-09 |
| D-007 | pgvector on RDS replaces ChromaDB | Approve: one fewer stateful store, and it fixes multi-instance RAG | W8-05 |
| D-008 | Region: `ap-south-1` if Bedrock offers the chosen models there; otherwise an approved alternative | Mumbai for DPDP | W8-01, W8-09 |
| D-009 | Bedrock models for OCR and chat (default Claude Opus 5.5; Sonnet 5.5 or Haiku 5.5 to cut cost) | Measure on the eval sets, then decide | W8-02, W8-04 |
| D-010 | IaC tool: Terraform or AWS CDK (Python) | Either. CDK suits a Python team; Terraform is more portable | W8-09 |
| D-011 | Generative chat answers, superseding ADR-08 (deterministic chat) and ADR-09 (no streaming) | Approve with grounding-only prompts and the "not found" fallback kept | W8-04 |
| D-012 | Hosting layout: (a) all on AWS behind an ALB with a domain (§3), or (b) no domain: frontend on Vercel, backend behind CloudFront (§3.1) | (b) until a domain is bought, then add the domain; no re-architecture needed | W8-08, W8-09, W8-14 |
