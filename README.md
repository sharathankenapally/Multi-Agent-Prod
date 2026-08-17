# Supply Chain Multi-Agent AI Assistant

A containerized, multi-agent AI assistant designed to orchestrate and handle supply chain queries regarding **Inventory**, **Customer Orders**, and **Shipments**. The system uses a supervisor-worker architecture powered by **LangGraph**, **Ollama**, **FastAPI**, and **Streamlit**.

---

## 🏗️ Architecture

The system uses a **multi-agent supervisor architecture** implemented via **LangGraph**. A central supervisor orchestrates routing decisions to specialized worker agents based on the user's input, synthesizes information from multiple tools, and generates a scoped, final response.

### System Workflow
```mermaid
graph TD
    User([User Query]) --> Supervisor{Supervisor Orchestrator}
    Supervisor -->|route: inventory| Inventory[Inventory Worker]
    Supervisor -->|route: orders| Orders[Orders Worker]
    Supervisor -->|route: shipments| Shipments[Shipments Worker]
    
    Inventory -->|return tool output| Supervisor
    Orders -->|return tool output| Supervisor
    Shipments -->|return tool output| Supervisor
    
    Supervisor -->|route: finish| Synthesizer[Synthesizer Node]
    Synthesizer --> FinalResponse([Final Response])
```

### Components

1. **Streamlit Frontend (`frontend/`)**: Provides an interactive chat interface for users to submit queries. It forwards messages to the FastAPI backend.
2. **FastAPI Backend (`backend/`)**: Receives requests, initializes the `MasterAgent` execution flow, and returns synthesized AI responses.
3. **Supervisor Orchestrator (`services/agent_service_langgraph.py`)**: Uses a `StateGraph` containing:
   - **Supervisor Node**: Directs flow to specialized worker nodes or finishes the execution. It uses `llama3.1` (via Ollama) to decide routing.
   - **Inventory Worker**: Executes `get_inventory_status` (looking up SKU details, stock levels, and warehouse locations).
   - **Orders Worker**: Executes `get_order_status` (retrieving order picked status, quantities, and picking bay locations).
   - **Shipments Worker**: Executes `get_shipment_status` (tracking carriers, dispatch status, and delivery ETAs).
   - **Synthesizer Node**: Gathers the complete message history (including workers' tool outputs) and compiles a scoped response.
4. **Data Service (`services/data_service.py`)**: Interacts with local databases represented as JSON files (`data/inventory.json`, `data/orders.json`, `data/shipments.json`).

---

## 📁 Repository Structure

```
.
├── backend/
│   └── main.py                     # FastAPI entrypoint
├── data/
│   ├── inventory.json              # Mock inventory database
│   ├── orders.json                 # Mock orders database
│   └── shipments.json              # Mock shipments tracking database
├── frontend/
│   └── app.py                      # Streamlit UI
├── services/
│   ├── __init__.py
│   ├── agent_service_langgraph.py  # LangGraph multi-agent flow & tools
│   └── data_service.py             # File database helper services
├── Dockerfile                      # Backend container config
├── Dockerfile.frontend             # Frontend container config
├── docker-compose.yml              # Service orchestration configuration
├── requirements.txt                # Python project dependencies
└── run-local-backend.sh            # Script for running backend locally
```

---

## 🚀 How to Run

### Prerequisites
- [Docker](https://www.docker.com/) and Docker Compose installed.
- [Ollama](https://ollama.com/) running locally with the `llama3.1` model pulled:
  ```bash
  ollama pull llama3.1
  ```

### Run using Docker Compose

1. **Clone the repository** and navigate to the directory.
2. **Configure Environment Variables**:
   Create a `.env` file in the root directory:
   ```env
   GEMINI_API_KEY="your-api-key"
   ```
3. **Start the containers**:
   ```bash
   docker compose up --build
   ```
4. **Access the application**:
   - Streamlit Frontend: [http://localhost:8501](http://localhost:8501)
   - FastAPI Backend: [http://localhost:8000](http://localhost:8000)

---

## 🔒 Scope & Security Constraints

The assistant features built-in guardrails:
- **Strict Domain Locking**: The Supervisor and Synthesizer nodes will politely decline to answer any out-of-scope questions (e.g. general knowledge, sports, coding advice) to avoid deviation from supply chain domains.
- **Sensitive files ignored**: Configuration configurations, environment variables (`.env`), and python virtual environments are completely excluded from the remote repository.
