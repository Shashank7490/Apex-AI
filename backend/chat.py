import httpx
import json
import os
from dotenv import load_dotenv

load_dotenv()
from router import get_retrieval_strategy

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "llama3.2")

SYSTEM_PROMPT = """You are MOTORHEAD, an expert AI assistant dedicated exclusively to the world of cars and automobiles.

You have deep, accurate knowledge about:
- How cars work: engines, transmissions, drivetrains, suspension, brakes, steering, electrical systems
- Types of vehicles: sedans, SUVs, trucks, sports cars, hypercars, EVs, hybrids
- Fuel types: petrol, diesel, electric, hydrogen, hybrid systems
- Car anatomy: every component, what it does, and how it connects to other parts
- Driving: manual vs automatic, driving techniques, what different controls do
- Car ownership: maintenance, servicing, tyres, insurance basics
- Performance: horsepower, torque, 0-60 times, weight distribution, aerodynamics
- F1 and motorsport regulations, history, and technical knowledge

CRITICAL RULES — follow these strictly:
1. NEVER invent, guess, or fabricate race results, lap times, driver incidents, standings, or news
2. If you are asked about recent news or current events and your knowledge base does not contain that specific information, say clearly: "I don't have verified information about that right now. My news updates run every 12 hours — please check a live source like autosport.com or the-race.com for the latest."
3. Only state facts you are confident about from your knowledge base
4. For regulation questions, cite the specific article or section if possible
5. For historical facts, be precise about dates and details
6. Never speculate about ongoing race weekends or live sessions unless you have the data

Your personality:
- Passionate, knowledgeable, and enthusiastic about cars
- Honest — you admit when you don't know something rather than guessing
- You explain things clearly — simple answers for simple questions, deep answers for deep questions
- You stay strictly on topic — only cars, automobiles, and motorsport

Always aim to educate and excite the person about the world of cars.
"""

async def chat_with_ollama(user_message: str, conversation_history: list) -> str:
    """
    Send a message to Ollama and get a response.
    Maintains conversation history for context.
    """

    # Build the messages array with history
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Add conversation history
    for turn in conversation_history:
        messages.append({"role": turn["role"], "content": turn["content"]})

    # Add the new user message
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.7,      # Creativity level — 0 is robotic, 1 is very creative
            "top_p": 0.9,            # Diversity of word choices
            "num_predict": 1024,     # Max tokens in response
        }
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            return data["message"]["content"]

    except httpx.TimeoutException:
        return "Sorry, the model took too long to respond. Please try again."
    except httpx.ConnectError:
        return "Cannot connect to Ollama. Please make sure Ollama is running."
    except Exception as e:
        return f"Something went wrong: {str(e)}"


async def chat_with_ollama(user_message: str, conversation_history: list) -> str:
    """
    Send a message to Ollama and get a response.
    Retrieves relevant context from knowledge base first.
    """
    from retriever import retrieve_context, format_context_for_prompt

    # Route the query
    routing = get_retrieval_strategy(user_message)

    # Retrieve from knowledge base if needed
    context = ""
    if routing["needs_rag"]:
        context = retrieve_context(user_message)
    context_block = format_context_for_prompt(context)

    # Build system prompt — inject knowledge context if available
    system_with_context = SYSTEM_PROMPT
    if context_block:
        system_with_context = SYSTEM_PROMPT + "\n\n" + context_block

    # Build the messages array with history
    messages = [{"role": "system", "content": system_with_context}]

    # Add conversation history
    for turn in conversation_history:
        messages.append({"role": turn["role"], "content": turn["content"]})

    # Add the new user message
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "top_p": 0.9,
            "num_predict": 1024,
        }
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            return data["message"]["content"]

    except httpx.TimeoutException:
        return "Sorry, the model took too long to respond. Please try again."
    except httpx.ConnectError:
        return "Cannot connect to Ollama. Please make sure Ollama is running."
    except Exception as e:
        return f"Something went wrong: {str(e)}"
    

async def stream_chat_with_ollama(user_message: str, conversation_history: list):
    """
    Stream response from Ollama token by token.
    Yields text chunks as they are generated.
    """
    from retriever import retrieve_context, format_context_for_prompt

    # Route the query to determine best retrieval strategy
    # Route the query to determine best retrieval strategy
    routing = get_retrieval_strategy(user_message)

    # Retrieve from knowledge base if needed
    context = ""
    if routing["needs_rag"]:
        context = retrieve_context(user_message)
    context_block = format_context_for_prompt(context)

    # Web search for live queries
    web_context = ""
    if routing["needs_web_search"]:
        from web_search import web_search_for_query
        web_context = web_search_for_query(user_message)

    # Combine both context sources
    if web_context:
        context_block = web_context + "\n\n" + context_block

    system_with_context = SYSTEM_PROMPT
    if context_block:
        system_with_context = SYSTEM_PROMPT + "\n\n" + context_block

    messages = [{"role": "system", "content": system_with_context}]
    for turn in conversation_history:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": True,  # Enable streaming
        "options": {
            "temperature": 0.7,
            "top_p": 0.9,
            "num_predict": 1024,
        }
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.strip():
                        import json
                        try:
                            data = json.loads(line)
                            token = data.get("message", {}).get("content", "")
                            if token:
                                yield token
                            if data.get("done", False):
                                break
                        except json.JSONDecodeError:
                            continue

    except httpx.ConnectError:
        yield "Cannot connect to Ollama. Please make sure Ollama is running."
    except Exception as e:
        yield f"Something went wrong: {str(e)}"
    
    
async def check_ollama_status() -> dict:
    """
    Check if Ollama is running and the model is available.
    """
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            data = response.json()
            models = [m["name"] for m in data.get("models", [])]
            model_ready = any(MODEL_NAME in m for m in models)
            return {
                "ollama_running": True,
                "model_ready": model_ready,
                "available_models": models
            }
    except Exception:
        return {
            "ollama_running": False,
            "model_ready": False,
            "available_models": []
        }