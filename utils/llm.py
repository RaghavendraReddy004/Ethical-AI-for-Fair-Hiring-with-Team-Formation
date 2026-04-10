import aiohttp
import asyncio
import json
import logging
import re

OLLAMA_URL = "http://localhost:11434"

# Simple memory cache for embeddings to prevent duplicate requests
EMBEDDING_CACHE = {}

def clean_json_response(text):
    """Attempt to extract json from a string that might have markdown code blocks."""
    match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        return match.group(1)
    
    # Try finding the first '{' and last '}'
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1:
        return text[start:end+1]
    return text

async def extract_info(text, session=None):
    prompt = """
    You are an AI specialized in reading text and extracting structured information.
    Extract the following from the provided text and return ONLY valid JSON.
    Do not add extra explanations or text outside the JSON object.
    
    Structure:
    {
       "skills": ["list", "of", "skills"],
       "experience": "string summary of total experience/roles",
       "education": "string summary of degrees/education",
       "tools": ["list", "of", "software", "tools"],
       "role": "string inferred primary role/job title"
    }

    Text:
    """ + text

    payload = {
        "model": "llama3.2",
        "messages": [
            {"role": "system", "content": "You output only valid JSON."},
            {"role": "user", "content": prompt}
        ],
        "stream": False,
        "format": "json"
    }

    try:
        if session:
            async with session.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=600) as response:
                response.raise_for_status()
                data = await response.json()
                res_text = data['message']['content']
                cleaned = clean_json_response(res_text)
                return json.loads(cleaned)
        else:
            async with aiohttp.ClientSession() as sess:
                async with sess.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=600) as response:
                    response.raise_for_status()
                    data = await response.json()
                    res_text = data['message']['content']
                    cleaned = clean_json_response(res_text)
                    return json.loads(cleaned)
    except Exception as e:
        logging.error(f"Extraction error: {e}")
        return {
           "skills": [],
           "experience": "",
           "education": "",
           "tools": [],
           "role": ""
        }

async def get_embedding(text, session=None):
    if not text:
        return []
        
    hash_key = hash(text)
    if hash_key in EMBEDDING_CACHE:
        return EMBEDDING_CACHE[hash_key]

    payload = {
        "model": "nomic-embed-text",
        "prompt": text
    }
    try:
        if session:
            async with session.post(f"{OLLAMA_URL}/api/embeddings", json=payload, timeout=600) as response:
                response.raise_for_status()
                data = await response.json()
                embedding = data.get('embedding', [])
                EMBEDDING_CACHE[hash_key] = embedding
                return embedding
        else:
            async with aiohttp.ClientSession() as sess:
                async with sess.post(f"{OLLAMA_URL}/api/embeddings", json=payload, timeout=600) as response:
                    response.raise_for_status()
                    data = await response.json()
                    embedding = data.get('embedding', [])
                    EMBEDDING_CACHE[hash_key] = embedding
                    return embedding
    except Exception as e:
        logging.error(f"Embedding error: {e}")
        return []

async def generate_explanation(jd_info, resume_info, score, session=None):
    prompt = f"""
    Job Description Needs:
    Skills: {', '.join(jd_info.get('skills', []))}
    Role: {jd_info.get('role', '')}
    
    Candidate Has:
    Skills: {', '.join(resume_info.get('skills', []))}
    Role: {resume_info.get('role', '')}
    
    The candidate received a match score of {score:.2f} (1.0 is highest).
    Write a 1-sentence concise explanation of why this candidate is a good or poor fit for the role.
    No conversational fluff, just the explanation.
    """

    payload = {
        "model": "llama3.2",
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "stream": False
    }

    try:
        if session:
            async with session.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=600) as response:
                response.raise_for_status()
                data = await response.json()
                return data['message']['content'].strip()
        else:
            async with aiohttp.ClientSession() as sess:
                async with sess.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=600) as response:
                    response.raise_for_status()
                    data = await response.json()
                    return data['message']['content'].strip()
    except Exception as e:
        logging.error(f"Explanation error: {e}")
        return "Could not generate explanation."
