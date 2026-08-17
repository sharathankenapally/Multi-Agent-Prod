from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from services.agent_service_langgraph import MasterAgent

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str


master_agent = MasterAgent()


@app.get("/")
def home():
    """Health check endpoint to ensure API is online."""
    return {"status": "online", "service": "Supply Chain Multi-Agent"}


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    """POST endpoint that receives the user message and runs the Master Agent."""
    query = request.message
    
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
        
    try:
        response_text = await master_agent.async_run(query)
        return {"response": response_text}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
