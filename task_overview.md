# Development task

## Project: Agentic RAG Chatbot Prototype

### Objective
Build a functional, documented and reproducible Agentic RAG chatbot using Python and LangGraph. Demonstrate knowledge of agentic architectures, modular RAG systems, tool integration, evaluation and performance analysis.

## 1. Minimum Technical Requirements

| Component | Requirement |
|---|---|
| Language | Python |
| Framework | LangGraph |
| Main workflow | At least 5 nodes |
| Tools | At least 2, including one non-retrieval tool |
| RAG | Dedicated modular RAG subgraph |
| LLM | Open-source, locally runnable model |
| UI | Streamlit |
| Containerization | Dockerfile (mandatory) |
| Functional evaluation | 10–20 test questions |
| Load testing | 50–200 queries |

**Main workflow must demonstrate:**
- Autonomous decision-making (conditional routing).
- Task decomposition and independent execution.
- State management for intermediate results.

The RAG subgraph is separate and does not count towards the 5 main workflow nodes.

## 2. Problem and Data Source

Choose a real-world problem/use case and explain:
- Why the problem is relevant.
- What user need it addresses.
- Why Agentic RAG is suitable.

Use any freely chosen textual data source (PDFs, public datasets, articles, etc.). Processing quality and scalable data integration matter more than dataset size.

## 3. Technical Constraints

- No paid APIs.
- Use an open-source LLM compatible with local hardware.
- Briefly justify model selection and trade-offs.
- Dummy LLMs are explicitly accepted if running a real model is not possible.
- Streamlit UI must demonstrate the agent's main execution steps and RAG results.
- Dockerfile is mandatory.
- Docker Compose is optional but beneficial for multi-component applications.

## 4. Evaluation and Performance

### Functional Evaluation
- Create a 10–20 question test set.
- Evaluate either an individual node or the complete agentic workflow.

### Load Testing
- Run 50–200 queries.
- Report basic latency metrics.
- Identify the main performance bottleneck.
- Suggest 1–2 concrete optimizations.

No specific evaluation framework, metrics or load-testing tool is prescribed.

## 5. Deliverables

A Git repository containing:

- Complete source code.
- Dockerfile.
- Optional docker-compose.yml.
- README.md covering:
  - Problem description and objectives.
  - Architecture overview and design decisions.
  - Functional evaluation results.
  - Performance test results.
  - Installation and execution instructions.

## 6. Evaluation Criteria

- Code quality and readability.
- Reproducibility.
- Relevance and justification of the chosen problem.
- Agentic architecture and LangGraph implementation quality.
- Evaluation methodology and conclusions.
- Performance analysis and bottleneck identification.

## 7. Additional Constraints / Flexibility

The assignment does not specify:
- A particular LLM, embedding model or vector database.
- Minimum dataset size.
- More than two tools.
- A specific evaluation framework or scoring method.
- A specific load-testing tool.
- Cloud deployment.
- Authentication or production-grade security.

**Overall:** This is an engineering prototype, not a production-ready application. Focus on a coherent architecture, meaningful agentic behaviour, reproducibility and well-documented evaluation rather than unnecessary complexity.