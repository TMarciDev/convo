# Roadmap: AWS, Bedrock and Databricks

The second roadmap: it moves the chatbot onto AWS, with Bedrock models behind Databricks, and makes every change measurable there. It runs alongside `ROADMAP.md`, whose phase 2 evaluation it reuses and partly finishes in MLflow.

Same rules as `ROADMAP.md`: one task per session, a later task gets its check when the task before it is done, finished tasks are ticked and kept to one line. Tasks are numbered `<phase>.<task>` within this file; a task of the other roadmap is named "main 2.3".

Each task lists under **Cloud** what has to be created or set up in AWS and Databricks for it; a task's cloud items are done before its check can pass. Items marked **(bills while it exists)** cost money even when idle: delete or stop them between work sessions.

## The big picture

Databricks runs in our own AWS account (S3 storage, Bedrock as an external model), so Bedrock serves the models and Databricks carries the evaluation, the monitoring and the deployment around them. Phases 1–4 use only what solves a problem we measured; phase 5 holds the extras, each started only when its reason applies.

1. **Bedrock behind the Databricks gateway.** The LLMs and the embedding model as serving endpoints; the backend reaches them through the OpenAI-compatible API, so the switch is a `base_url` in the serving config. Rate limits and fallbacks against the load test's 429s.
2. **Evaluation and tracing in MLflow.** The functional evaluation (main 2.2) and the retrieval metrics (main 2.3) as MLflow evaluation runs, with code scorers for our deterministic checks and a judge from another model family.
3. **Benchmark matrix.** Every model size × serving config on the same questions: accuracy, recall, latency and cost per question, side by side.
4. **Production loop.** The deployed agent, request logging, scorers on live traffic, a dashboard, and CI/CD that blocks a deploy when a metric drops.
5. **Extras, later.** The Prompt Registry, the data in Unity Catalog, Vector Search with hybrid search, the fine calculator as a UC function, and the review app for expert feedback. Each says when it is worth doing.

Unity Catalog comes with the workspace (1.1), but phases 1–4 use it only where Databricks requires it: the inference tables (4.2) and, with Agent Framework, the agent's model (4.1). The data stays in `data/runs/` and Chroma until phase 5. Until phase 4 the backend, Chroma and Phoenix keep running locally in Docker and call the cloud endpoints.

Not planned: a Spark rewrite of the ingest (119 articles need no cluster; it pays off only with many acts), fine-tuning before retrieval is fixed.

## Phase 1: Bedrock behind the Databricks gateway

- [ ] **1.1 Decisions and workspace**
  - Goal: the open choices settled and recorded in `DECISIONS.md`: whether the open-weight rule still holds; the chat models to benchmark (at least a small, a mid and a large size); the embedding model (Hungarian support); the judge model; the AWS region; the workspace (trial or Free Edition, checked against what phases 1–4 need)
  - Cloud:
    - [ ] AWS account: MFA on the root user, an admin identity (IAM Identity Center or IAM user) for daily work, and an AWS Budgets alert
    - [ ] Bedrock: in the chosen region, model access granted for every chosen chat, embedding and judge model
    - [ ] Databricks account and a workspace on AWS in the same region, with its S3 bucket and cross-account IAM role (the workspace setup creates both, and a Unity Catalog metastore with it)
    - [ ] Databricks CLI installed locally and logged in with OAuth as a `dev` profile (`databricks auth login --host <workspace-url>`)
  - Check: the `DECISIONS.md` entry names every choice above with its reason; `databricks current-user me` returns the user, and the chosen Bedrock models are enabled in the region
- [ ] **1.2 Serving endpoints in a bundle**
  - Goal: one serving endpoint per chosen Bedrock model and one for the embedding model, defined in a Databricks Asset Bundle (`databricks.yml`, a `dev` target), with the AWS credentials in a Databricks secret scope; each chat model checked for structured output with the `analyse` and `decompose` schemas
  - Cloud:
    - [ ] An IAM identity for Databricks to call Bedrock, with a policy allowing only `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream` on the chosen models
    - [ ] A Databricks secret scope holding that identity's credentials
    - [ ] External-model serving endpoints (provider Amazon Bedrock): one per chat model, one for embeddings, deployed with `databricks bundle deploy -t dev`
    - [ ] `CAN_QUERY` on the endpoints for the user
  - Check: set when 1.1 is done
- [ ] **1.3 Serving through the gateway**
  - Goal: a serving config per model (`experiments/serving/bedrock-<size>.yaml`) and a new ingest run embedded with the chosen embedding model, both through the Databricks endpoints; the Databricks token as `LLM_API_KEY` and `EMBEDDING_API_KEY`
  - Cloud:
    - [ ] A personal access token with an expiry date, for the local backend and ingest, in `.env` (replaced by a service principal in 4.3)
    - [ ] The workspace's OpenAI-compatible URL (`https://<workspace-url>/serving-endpoints`) as `base_url` in the serving and ingest configs
  - Check: set when 1.2 is done
- [ ] **1.4 Rate limits, retries and fallbacks**
  - Goal: gateway rate limits and a fallback model on the endpoints, a client backoff that honours `Retry-After`, and the load test rerun against the baseline (43 of 118 failed)
  - Cloud:
    - [ ] AI Gateway on every chat endpoint: rate limits, usage tracking, and a fallback model
    - [ ] Bedrock service quotas checked in the region (requests and tokens per minute per model), and an increase requested if the load test needs more
  - Check: set when 1.3 is done

## Phase 2: evaluation and tracing in MLflow

- [ ] **2.1 MLflow tracing**
  - Goal: every question traced in MLflow with the same per-node spans as Phoenix, tagged with the serving config and run; whether Phoenix stays is decided and recorded
  - Cloud:
    - [ ] An MLflow experiment in the workspace for serving traces
    - [ ] The local backend's `.env`: `MLFLOW_TRACKING_URI=databricks`, `DATABRICKS_HOST`, `DATABRICKS_TOKEN` and the experiment name
  - Check: set when 1.4 is done
- [ ] **2.2 Functional evaluation in MLflow**
  - Goal: the 21 labelled questions (`data/eval/functional/labels.jsonl`, read locally) evaluated with `mlflow.genai.evaluate`; code scorers for the route, the fine calculator's inputs, the expected articles and the citation check; an answer judge from another model family than the one answering; the prompts' git commit logged with every run
  - Cloud:
    - [ ] A serving endpoint for the judge model, in the bundle (if it is not one of 1.2's)
    - [ ] An MLflow experiment for evaluation runs
  - Check: set when 2.1 is done
- [ ] **2.3 Retrieval metrics in MLflow**
  - Goal: main 2.3 (recall at 1, 5 and 10, MRR, context tokens on the generated questions) logged as an MLflow run, the baseline for phase 3 and for 5.4
  - Cloud:
    - [ ] Nothing new: the runs go to 2.2's experiment, and retrieval still uses the local Chroma
  - Check: set when 2.2 is done

## Phase 3: benchmark matrix

- [ ] **3.1 Benchmark job**
  - Goal: one Databricks job that runs 2.2, 2.3 and a load-test sample for every model × serving config in a list, each as an MLflow run with the same tags
  - Cloud:
    - [ ] Decided where the backend runs for the job: a job on Databricks cannot reach the local Docker stack, so either the matrix runs locally and only logs to MLflow, or the backend is deployed first (part of 4.1)
    - [ ] The job in the bundle, on serverless job compute
    - [ ] A service principal as the job's run-as identity, with `CAN_QUERY` on every endpoint and write access to the experiments
    - [ ] An endpoint for every model in the matrix (from 1.2)
  - Check: set when 2.3 is done
- [ ] **3.2 Cost per question**
  - Goal: tokens and cost per question and per node, from the gateway's usage tables, added to each benchmark run
  - Cloud:
    - [ ] Read access to the serving usage system table (filled by 1.4's usage tracking)
    - [ ] A serverless SQL warehouse to query it **(bills while running; set auto-stop)**
    - [ ] The Bedrock price per model in the region, kept in a config, because the usage table has tokens, not money
  - Check: set when 3.1 is done
- [ ] **3.3 Results and the default model**
  - Goal: the comparison table in the README and `EXPERIMENTS.md`, and the default model and config chosen from it
  - Cloud:
    - [ ] The endpoints of the models not chosen deleted from the bundle
  - Check: set when 3.2 is done

## Phase 4: production loop

- [ ] **4.1 Deployed agent**
  - Goal: the backend and the UI deployed on AWS; the target (Agent Framework, Databricks Apps or ECS) decided and recorded
  - Cloud:
    - [ ] The retriever hosted with the backend: the served run's Chroma collection shipped with it or run next to it, since Vector Search is an extra (5.3)
    - [ ] Tracing to MLflow, or Phoenix deployed too, as 2.1 decided
    - By the chosen target, one of:
      - [ ] Agent Framework: the agent logged as a model in Unity Catalog, and its serving endpoint with the model endpoints it uses declared as resources **(bills while it exists, unless it scales to zero)**
      - [ ] Databricks Apps: an app for the UI and the backend, and its service principal's `CAN_QUERY` on the endpoints
      - [ ] ECS: an ECR repository, an ECS Fargate service behind a load balancer, the Databricks token in AWS Secrets Manager **(bills while running)**
  - Check: set when 3.3 is done
- [ ] **4.2 Monitoring**
  - Goal: requests and answers logged to inference tables, the 2.2 scorers run on a sample of live traces, and a dashboard of latency, errors, cost and scores over time
  - Cloud:
    - [ ] A Unity Catalog schema for the inference tables
    - [ ] Payload logging (inference table) on the agent's endpoint, or on the model endpoints if the agent is not a serving endpoint
    - [ ] The 2.2 scorers registered for production monitoring on the serving experiment
    - [ ] A dashboard on 3.2's SQL warehouse, and SQL alerts on the error rate and the scores
    - [ ] A Databricks budget policy or cost alert for the workspace
  - Check: set when 4.1 is done
- [ ] **4.3 CI/CD with an evaluation gate**
  - Goal: GitHub Actions run the unit tests and Pyright, deploy the bundle to `dev`, run the evaluation, and promote to `prod` only if no metric falls below its threshold
  - Cloud:
    - [ ] A `prod` target in the bundle, with its own endpoints
    - [ ] A service principal for CI with deploy rights on `dev` and `prod`, authenticated from GitHub by workload identity federation (or an OAuth secret)
    - [ ] GitHub repository secrets and variables: the workspace URL and the service principal's client id
    - [ ] With ECS: an AWS IAM role GitHub can assume through OIDC, to push images to ECR
    - [ ] The personal access token of 1.3 revoked
  - Check: set when 4.2 is done

## Phase 5: extras, later

Optional. Each task starts only when its "Worth it when" holds, and is kept only if it measurably helps or is needed; otherwise the reason it was skipped goes to `DECISIONS.md`.

- [ ] **5.1 Prompts in the Prompt Registry**
  - Goal: the prompts of the serving config registered with versions, and the prompt versions logged with every evaluation run
  - Worth it when: prompts are edited outside git (by a reviewer in the UI), or several deployed versions must be traced to their scores; until then the git commit of 2.2 does this
  - Cloud:
    - [ ] A Unity Catalog schema for the prompts, with create and read rights for the token's identity
  - Check: set when phase 4 is done
- [ ] **5.2 Ingest into Unity Catalog**
  - Goal: the ingest as a Databricks job running the existing package, writing the raw act to a Volume and the articles, chunks, questions and toolbox entries to Delta tables, one version per run
  - Worth it when: the bot serves several acts (main phase 4, or any act by CELEX number), so runs, lineage and access need managing; at 119 articles `data/runs/` and git are enough
  - Cloud:
    - [ ] A catalog and `dev` schema for the project, a Volume for the raw act, and the tables
    - [ ] The ingest package built as a wheel and deployed with the job in the bundle, on serverless job compute
    - [ ] Outbound access from the job to EUR-Lex and to Hugging Face (the tokenizer), or the tokenizer cached in a Volume
    - [ ] The ingest traced to an MLflow experiment (today it stops without Phoenix)
  - Check: set when 5.1 is done or skipped
- [ ] **5.3 Vector Search behind a config switch**
  - Goal: a Delta Sync index on the chunks table, and a serving-config setting that picks Chroma or Vector Search
  - Worth it when: 5.2 is done, and the corpus or the hosting makes Chroma a burden, or 5.4's hybrid search is to be tested
  - Cloud:
    - [ ] A Vector Search endpoint **(bills while it exists)**
    - [ ] Change Data Feed on the chunks table
    - [ ] A Delta Sync index per run, on the embeddings 5.2 wrote
    - [ ] `SELECT` on the index for the backend's token
  - Check: set when 5.2 is done or skipped
- [ ] **5.4 Hybrid search and chunk sizes**
  - Goal: the phase 3 retrieval tests of the main roadmap on Vector Search (dense vs. hybrid, 512 vs. 1024), each kept only if 2.3's metrics improve
  - Worth it when: 5.3 is done
  - Cloud:
    - [ ] An ingest run and an index for each chunk size, on the same Vector Search endpoint; the losing indexes deleted
  - Check: set when 5.3 is done or skipped
- [ ] **5.5 The fine calculator as a Unity Catalog function**
  - Goal: `calculate_max_fine` as a governed UC function reading the reviewed toolbox table, with the same unit tests passing
  - Worth it when: other agents or teams need the same tool; for this bot alone it adds a SQL warehouse call, latency and cost to a pure Python function
  - Cloud:
    - [ ] The Python function in the project schema, and the toolbox as a table
    - [ ] `EXECUTE` on the function for the backend's identity, and 3.2's SQL warehouse to run it
  - Check: set when 5.4 is done or skipped
- [ ] **5.6 Review app for expert feedback**
  - Goal: domain experts (lawyers) review answers in the review app, by chatting with the agent or in a labeling session over saved traces, with label questions matching `labels.jsonl` (correct, missing facts, citations right); their labels added to the evaluation dataset, and the 2.2 judge's agreement with them measured
  - Worth it when: at least one domain expert is available to review; without one, the hand-written labels of 2.2 stay the reference
  - Cloud:
    - [ ] The agent deployed with Agent Framework (4.1), or its traces in the serving experiment (2.1), as the review app needs one of them
    - [ ] Databricks accounts for the reviewers, with access to the review app and nothing else in the workspace
    - [ ] A labeling session with the label questions, on the serving experiment
    - [ ] A Unity Catalog schema for the evaluation dataset the labels go into
  - Check: set when 5.5 is done or skipped
