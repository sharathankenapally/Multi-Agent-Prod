

from typing import TypedDict, Annotated, Sequence
# pyrefly: ignore [missing-import]
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
# pyrefly: ignore [missing-import]
from langgraph.graph.message import add_messages
# pyrefly: ignore [missing-import]
from langchain_core.tools import tool
# pyrefly: ignore [missing-import]
from langchain_ollama import ChatOllama
# pyrefly: ignore [missing-import]
from langgraph.graph import StateGraph, END
import services.data_service as ds
import json
from dotenv import load_dotenv

load_dotenv()

@tool
def get_inventory_status(sku: str) -> dict:
    """Looks up current stock levels and details for a specific product SKU.
    
    Args:
        sku: The product SKU code, e.g. "SKU1001" or "SKU1002"
    """
    inventory = ds.read_json_file("inventory.json")
    for item in inventory:
        if item["sku"].upper() == sku.upper():
            return item
    return {"error": f"Product SKU {sku} not found."}


@tool
def get_order_status(order_id: str) -> dict:
    """Looks up warehouse picking progress and bay location for a customer order.
    
    Args:
        order_id: The order identifier, e.g. "ORD5001"
    """
    orders = ds.read_json_file("orders.json")
    for order in orders:
        if order["order_id"].upper() == order_id.upper():
            return order
    return {"error": f"Order {order_id} not found."}


@tool
def get_shipment_status(shipment_id: str) -> dict:
    """Tracks courier tracking status, carrier name, and delivery ETA for a shipment.
    
    Args:
        shipment_id: The shipment tracking identifier, e.g. "SH9001"
    """
    shipments = ds.read_json_file("shipments.json")
    for shipment in shipments:
        if shipment["shipment_id"].upper() == shipment_id.upper():
            return shipment
    return {"error": f"Shipment {shipment_id} not found."}



class AgentState(TypedDict):
    # Holds conversation messages (add_messages appends messages automatically)
    messages: Annotated[Sequence[BaseMessage], add_messages]
    # Holds the router routing destination
    next_worker: str



# Initialize Ollama Model
llm = ChatOllama(
    model="llama3.1",
    temperature=0
)

def extract_text(content) -> str:
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        texts = []
        for part in content:
            if isinstance(part, dict) and "text" in part:
                texts.append(part["text"])
            elif isinstance(part, str):
                texts.append(part)
        return "".join(texts)
    return str(content)


def supervisor_node(state: AgentState):
    """The central orchestrator node that decides who routes next."""
    messages = state["messages"]
    print("--- SUPERVISOR NODE ---", flush=True)
    print(f"Conversation history length: {len(messages)}", flush=True)
    
    system_prompt = (
        "You are the Supervisor Orchestrator for a supply chain system.\n"
        "Your worker nodes are: 'inventory', 'orders', and 'shipments'.\n"
        "Review the conversation history and decide what to do next.\n"
        "\n"
        "CRITICAL RULES:\n"
        "1. If the user query asks to check if there is enough stock/inventory for an order, you MUST route to BOTH 'orders' (to get quantity needed) and 'inventory' (to get stock level available). Do NOT route to 'finish' until you have retrieved both values.\n"
        "2. If the user query requires tracking a package or order shipping details, ensure you route to 'shipments' to get tracking data.\n"
        "3. Out of Scope: If the user's query is completely unrelated to supply chain management, inventory, orders, or shipment tracking (e.g., sports, general knowledge, celebrities, coding help), route immediately to 'finish'.\n"
        "\n"
        "Return ONLY one of the following lowercase words:\n"
        "- 'inventory' if you need to fetch stock level details for a SKU\n"
        "- 'orders' if you need order details or picking progress\n"
        "- 'shipments' if you need carrier status or delivery tracking ETAs\n"
        "- 'finish' if you have gathered all necessary information to write the final response to the user."
    )
    
    # Send history to Ollama to decide routing
    response = llm.invoke([SystemMessage(content=system_prompt)] + list(messages))
    next_step = extract_text(response.content).strip().lower()
    print(f"Supervisor raw output: {repr(next_step)}", flush=True)
    
    # Clean and classify the model response to prevent infinite routing loops
    cleaned_step = next_step.replace("'", "").replace('"', "").replace(".", "").strip()
    
    if cleaned_step == "inventory":
        next_worker = "inventory"
    elif cleaned_step in ("orders", "orders'", "order"):
        next_worker = "orders"
    elif cleaned_step in ("shipments", "shipment"):
        next_worker = "shipments"
    elif cleaned_step == "finish":
        next_worker = "finish"
    else:
        # Fallback: check "finish" first to prevent infinite routing loops
        if "finish" in cleaned_step:
            next_worker = "finish"
        elif "inventory" in cleaned_step:
            next_worker = "inventory"
        elif "order" in cleaned_step:
            next_worker = "orders"
        elif "ship" in cleaned_step:
            next_worker = "shipments"
        else:
            next_worker = "finish"
        
    print(f"Supervisor routed to: {next_worker}", flush=True)
    return {"next_worker": next_worker}


# Create custom worker nodes that invoke the model to get tool arguments and run the tool
def make_worker_node(tool_func):
    def node(state: AgentState):
        print(f"--- WORKER NODE: {tool_func.name} ---", flush=True)
        messages = state["messages"]
        model_with_tool = llm.bind_tools([tool_func])
        response = model_with_tool.invoke(messages)
        print(f"Worker response content: {response.content}", flush=True)
        print(f"Worker response tool_calls: {response.tool_calls}", flush=True)
        
        tool_outputs = []
        if response.tool_calls:
            for tool_call in response.tool_calls:
                args = tool_call["args"]
                result = tool_func.invoke(args)
                print(f"Worker executed tool with args {args} -> result: {result}", flush=True)
                tool_msg = ToolMessage(
                    content=json.dumps(result),
                    tool_call_id=tool_call["id"],
                    name=tool_call["name"]
                )
                tool_outputs.append(tool_msg)
                
        return {"messages": [response] + tool_outputs}
    return node

inventory_node = make_worker_node(get_inventory_status)
orders_node = make_worker_node(get_order_status)
shipments_node = make_worker_node(get_shipment_status)



workflow = StateGraph(AgentState)

# 1. Add Nodes
workflow.add_node("supervisor", supervisor_node)
workflow.add_node("inventory", inventory_node)
workflow.add_node("orders", orders_node)
workflow.add_node("shipments", shipments_node)

# 2. Add routing edges (workers always report back to supervisor)
workflow.add_edge("inventory", "supervisor")
workflow.add_edge("orders", "supervisor")
workflow.add_edge("shipments", "supervisor")

# 3. Add conditional routing edges
def route_next(state: AgentState):
    if state["next_worker"] == "finish":
        return END
    return state["next_worker"]

workflow.add_conditional_edges("supervisor", route_next)

# Set entrypoint
workflow.set_entry_point("supervisor")

# Compile the graph
graph = workflow.compile()


class MasterAgent:
    """MasterAgent wrapper mimicking original service for backend compatibility."""
    
    async def async_run(self, query: str) -> str:
        # Wrap query in a HumanMessage
        initial_state = {"messages": [HumanMessage(content=query)]}
        
        # Invoke the LangGraph workflow
        final_state = await graph.ainvoke(initial_state)
        
        # Once the graph finishes, the final state contains all messages.
        # We ask Ollama to write the final summary based on the conversation history.
        summary_prompt = (
            "You are the final synthesizer for a supply chain system assistant.\n"
            "Review the conversation history containing worker tool outputs and write a response.\n"
            "\n"
            "CRITICAL SCOPE RULE:\n"
            "Your expertise is strictly limited to supply chain management, inventory, orders, and shipments. "
            "If the user query is about any unrelated topic (such as sports, general knowledge, celebrities, coding help, or general chatter outside supply chain), "
            "you MUST politely refuse to answer and state that you can only assist with supply chain queries. "
            "Do NOT suggest alternative topics, give examples, or attempt to pivot the conversation back to supply chain (e.g., do NOT mention how sports/cricket might relate to logistics). Keep the response short, simple, and direct."
        )
        
        summary = llm.invoke(
            [SystemMessage(content=summary_prompt)] + 
            list(final_state["messages"]) + 
            [HumanMessage(content="Please synthesize the final response now.")]
        )
        return extract_text(summary.content)
