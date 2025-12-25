"""
AgentScope Agents Implementation
"""
from typing import List, Optional, Union
import json
import inspect
import os
from openai import OpenAI
from agentscope.agent import AgentBase
from agentscope.message import Msg
from ..utils.mcp_wrapper import mcp_amap_text_search, mcp_amap_weather

class AttractionAgent(AgentBase):
    def __init__(self, name: str, model=None):
        super().__init__()
        self.name = name
        self.model = model
        
    async def reply(self, x: dict = None) -> dict:
        content = x.content if x else "{}"
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except:
                pass
        
        city = content.get("city")
        preferences = content.get("preferences", [])
        
        keywords = " ".join(preferences) if preferences else "Attraction"
        
        tool_res = mcp_amap_text_search(keywords=keywords, city=city)
        
        if tool_res.status == "SUCCESS":
             return Msg(self.name, content=tool_res.content, role="assistant")
        else:
             return Msg(self.name, content=f"Failed to find attractions: {tool_res.content}", role="assistant")

class WeatherAgent(AgentBase):
    def __init__(self, name: str, model=None):
        super().__init__()
        self.name = name
        self.model = model
        
    async def reply(self, x: dict = None) -> dict:
        content = x.content if x else "{}"
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except:
                pass
                
        city = content.get("city")
        
        tool_res = mcp_amap_weather(city=city)
        
        if tool_res.status == "SUCCESS":
             return Msg(self.name, content=tool_res.content, role="assistant")
        else:
             return Msg(self.name, content=f"Failed to find weather: {tool_res.content}", role="assistant")

class HotelAgent(AgentBase):
    def __init__(self, name: str, model=None):
        super().__init__()
        self.name = name
        self.model = model
        
    async def reply(self, x: dict = None) -> dict:
        content = x.content if x else "{}"
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except:
                pass

        city = content.get("city")
        accommodation = content.get("accommodation", "Hotel")
        
        tool_res = mcp_amap_text_search(keywords=accommodation, city=city)
        
        if tool_res.status == "SUCCESS":
             return Msg(self.name, content=tool_res.content, role="assistant")
        else:
             return Msg(self.name, content=f"Failed to find hotels: {tool_res.content}", role="assistant")

class PlannerAgent(AgentBase):
    """
    Synthesizes the plan using valid LLM calls.
    """
    def __init__(self, name: str, model=None):
        super().__init__()
        self.name = name
        self.model = model  # 保留,但不再使用 AgentScope 的 model 调用 LLM

        base_url = (
            os.getenv("OPENAI_BASE_URL")
            or os.getenv("LLM_BASE_URL")
            or "https://api-inference.modelscope.cn/v1"
        )
        api_key = (
            os.getenv("OPENAI_API_KEY")
            or os.getenv("LLM_API_KEY")
            or os.getenv("MODELSCOPE_API_KEY")
            or "ms-d1fcf17b-ce7f-424f-9b1a-a8a409342bf3"
        )
        self._client = OpenAI(base_url=base_url, api_key=api_key)
        self._model_name = (
            os.getenv("OPENAI_MODEL")
            or os.getenv("LLM_MODEL_ID")
            or "Qwen/Qwen3-32B"
        )

    async def reply(self, x: dict = None) -> dict:
        content = x.content if x else "{}"
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except:
                content = {}
                
        req = content
        
        # Construct prompt
        prompt = f"""
    You are a professional trip planner. Create a detailed {req.get('travel_days')} day trip plan for {req.get('city')}.
    
    **Request Details:**
    - Date: {req.get('start_date')} to {req.get('end_date')}
    - Preferences: {req.get('preferences')}
    - Transportation: {req.get('transportation')}


**Context Info:**
- Attractions: {req.get('attraction_data')}
- Weather: {req.get('weather_data')}
- Hotels: {req.get('hotel_data')}

**Requirements:**
1. For attractions:
   - Provide realistic visit_duration (in minutes) for each attraction based on the type and typical visit time.
   - Common durations: museums (90-120min), parks (60-90min), temples (60-90min), zoos/aquariums (150-180min), amusement parks (240-300min).
2. For hotels:
   - Prefer choosing hotels that are reasonably close to the main attractions of that day.
   - Try to avoid using exactly the same hotel for every single day unless the user stays in one fixed city center hotel is clearly the best choice.
3. Return a VALID JSON object matching this structure (NO Markdown keys):
{{
  "city": "...",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {{
      "date": "...",
      "day_index": 0,
      "description": "...",
      "transportation": "...",
      "accommodation": "...",
      "hotel": {{ "name": "...", "address": "...", "price_range": "..." }},
      "attractions": [ {{ "name": "...", "address": "...", "description": "...", "visit_duration": 90 }} ],
      "meals": [ {{ "type": "breakfast", "name": "...", "description": "..." }} ]
    }}
  ],
  "weather_info": [ {{ "date": "...", "day_weather": "...", "night_weather": "..." }} ],
  "overall_suggestions": "...",
  "budget": {{ "total": 0, "total_attractions": 0, "total_hotels": 0, "total_meals": 0, "total_transportation": 0 }}
}}
3. Ensure valid JSON.
"""
        # 调用 ModelScope 兼容的 OpenAI 接口,避免 AgentScope 内部的 stream_options 参数冲突
        completion = self._client.chat.completions.create(
            model=self._model_name,
            messages=[{"role": "user", "content": prompt}],
            stream=False,
            extra_body={
                "enable_thinking": False,
            },
        )
        content = ""
        if completion.choices and completion.choices[0].message:
            content = completion.choices[0].message.content or ""

        return Msg(name=self.name, content=content, role="assistant")
