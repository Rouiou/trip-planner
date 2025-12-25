"""Multi-Agent Trip Planner System using AgentScope"""
import json

import agentscope
from agentscope.agent import UserAgent
from agentscope.message import Msg
from agentscope.model import DashScopeChatModel, OpenAIChatModel
from ..config_agentscope import get_agentscope_model_config
from ..models.schemas import TripRequest, TripPlan
from ..agents.agentscope_agents import AttractionAgent, WeatherAgent, HotelAgent, PlannerAgent

class MultiAgentTripPlanner:
    """Trip planning system orchestrated by AgentScope"""
    
    def __init__(self):
        """Initialize AgentScope and Agents"""
        print("🔄 Initializing AgentScope Trip Planner...")
        try:
            # Init AgentScope environment only
            agentscope.init()
            
            # Load Model Manually
            configs = get_agentscope_model_config()
            main_config = configs[0]
            model_type = main_config.get("model_type")
            model_cfg = main_config.get("config", {})
            
            model = None
            if model_type == "dashscope_chat":
                print("   Using DashScope Model")
                model = DashScopeChatModel(
                    config_name=main_config.get("config_name"),
                    **model_cfg
                )
            else:
                print("   Using OpenAI Model")
                model = OpenAIChatModel(
                    config_name=main_config.get("config_name"),
                    **model_cfg
                )
            
            # Init Agents with model instance
            self.attraction_agent = AttractionAgent(name="AttractionExpert", model=model)
            self.weather_agent = WeatherAgent(name="WeatherExpert", model=model)
            self.hotel_agent = HotelAgent(name="HotelExpert", model=model)
            self.planner_agent = PlannerAgent(name="TripPlanner", model=model)
            
            # User Proxy purely for initiating the conversation if needed, 
            # though here we might inject the message directly.
            self.user_proxy = UserAgent(name="User")
            
            print("✅ AgentScope initialized successfully.")
            
        except Exception as e:
            print(f"❌ Initialization failed: {str(e)}")
            import traceback
            traceback.print_exc()
            raise

    async def plan_trip(self, request: TripRequest) -> TripPlan:
        """
        Orchestrate the planning process sequentially.
        User -> Attraction -> Weather -> Hotel -> Planner -> Output
        """
        try:
            print(f"\n{'='*60}")
            print(f"🚀 Starting AgentScope Planning for {request.city}...")
            print(f"{'='*60}\n")
            
            # 1. Attraction Search
            print("📍 Querying Attractions...")
            # Note: AgentScope agents are usually callable if they implement __call__ or we use the pipeline
            # Since we implemented them as Agents, we can call them. 
            # We construct a Msg for input.
            attraction_content = json.dumps({"city": request.city, "preferences": request.preferences}, ensure_ascii=False)
            attraction_msg = await self.attraction_agent(Msg(name="User", content=attraction_content, role="user"))
            print(f"   Attractions Found: {str(attraction_msg.content)[:100]}...")
            
            # 2. Weather Query
            print("⛅ Querying Weather...")
            weather_content = json.dumps({"city": request.city}, ensure_ascii=False)
            weather_msg = await self.weather_agent(Msg(name="User", content=weather_content, role="user"))
            print(f"   Weather Info: {str(weather_msg.content)[:100]}...")
            
            # 3. Hotel Search
            print("🏨 Querying Hotels...")
            hotel_content = json.dumps({"city": request.city, "accommodation": request.accommodation}, ensure_ascii=False)
            hotel_msg = await self.hotel_agent(Msg(name="User", content=hotel_content, role="user"))
            print(f"   Hotels Found: {str(hotel_msg.content)[:100]}...")
            
            # 4. Plan Synthesis
            print("📝 Synthesizing Plan...")
            planner_input = {
                "city": request.city,
                "start_date": request.start_date,
                "end_date": request.end_date,
                "travel_days": request.travel_days,
                "transportation": request.transportation,
                "preferences": request.preferences,
                "attraction_data": attraction_msg.content,
                "weather_data": weather_msg.content,
                "hotel_data": hotel_msg.content
            }
            planner_content = json.dumps(planner_input, ensure_ascii=False)
            final_plan_msg = await self.planner_agent(Msg(name="System", content=planner_content, role="user"))


            
            # Step 5: Parse
            print("✨ Plan generated. Parsing...")
            trip_plan = self._parse_to_model(
                final_plan_msg.content,
                request,
                attraction_msg.content,
                weather_msg.content,
                hotel_msg.content,
            )
            
            return trip_plan

        except Exception as e:
            print(f"❌ Planning failed: {str(e)}")
            import traceback
            traceback.print_exc()
            # Return empty or fallback
            return self._create_fallback_plan(request)

    def _parse_to_model(
        self,
        content: str,
        request: TripRequest,
        attraction_raw: str,
        weather_raw: str,
        hotel_raw: str,
    ) -> TripPlan:
        """Parse LLM JSON response to Pydantic model, then补全经纬度和天气"""
        try:
            # Clean markdown
            json_str = content
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0].strip()

            data = json.loads(json_str)

            # 补充景点经纬度: 用 MCP 景点结果中的 location
            try:
                attraction_src = attraction_raw
                if isinstance(attraction_src, Msg):
                    attraction_src = attraction_src.content
                attraction_list = json.loads(attraction_src) if isinstance(attraction_src, str) else []
            except Exception:
                attraction_list = []

            name_to_location = {}
            name_to_price = {}
            for item in attraction_list or []:
                # 处理位置信息
                loc_str = item.get("location") or ""
                if isinstance(loc_str, str) and "," in loc_str:
                    try:
                        lng_s, lat_s = loc_str.split(",", 1)
                        lng = float(lng_s)
                        lat = float(lat_s)
                        name_to_location[item.get("name", "")] = {"longitude": lng, "latitude": lat}
                    except Exception:
                        continue

                # 处理价格信息
                price_info = item.get("price")
                if price_info and price_info != "N/A" and price_info != "":
                    try:
                        # 尝试将价格转换为数字
                        price_val = float(price_info)
                        if price_val > 0:
                            name_to_price[item.get("name", "")] = price_val
                    except (ValueError, TypeError):
                        pass

            for day in data.get("days", []) or []:
                for attr in day.get("attractions", []) or []:
                    if not attr.get("location") and name_to_location.get(attr.get("name")):
                        attr["location"] = name_to_location[attr["name"]]

                    # 设置景点价格和游览时间
                    if not attr.get("ticket_price") and name_to_price.get(attr.get("name")):
                        attr["ticket_price"] = int(name_to_price[attr["name"]])

                    # 设置景点游览时间
                    if not attr.get("visit_duration") or attr.get("visit_duration") == 0:
                        name = attr.get("name", "").lower()
                        if "博物馆" in name or "美术馆" in name or "历史" in name:
                            attr["visit_duration"] = 120  # 博物馆类需要2小时
                        elif "寺庙" in name or "古建筑" in name or "文化" in name:
                            attr["visit_duration"] = 90   # 文化古迹类1.5小时
                        elif "动物园" in name or "水族馆" in name:
                            attr["visit_duration"] = 180  # 动物园类3小时
                        elif "游乐园" in name or "主题公园" in name:
                            attr["visit_duration"] = 240  # 游乐场4-6小时
                        elif "公园" in name or "湖" in name or "花园" in name:
                            attr["visit_duration"] = 60   # 公园类1小时
                        elif "山" in name or "景区" in name or "风景区" in name:
                            attr["visit_duration"] = 150  # 山景类2.5小时
                        elif "商业街" in name or "步行街" in name or "购物" in name:
                            attr["visit_duration"] = 120  # 商业区2小时
                        elif "夜景" in name or "观景台" in name:
                            attr["visit_duration"] = 45    # 观景点45分钟
                        else:
                            # 其他景点根据描述估算时间
                            desc = attr.get("description", "").lower()
                            if "大" in desc or "宏大" in desc or "著名" in desc:
                                attr["visit_duration"] = 120  # 著名景点2小时
                            elif "小" in desc or "简短" in desc:
                                attr["visit_duration"] = 45   # 小景点45分钟
                            else:
                                # 默认1.5小时
                                import random
                                attr["visit_duration"] = random.choice([60, 90, 120, 150])

                    # 设置景点价格(如果还没设置)
                    if not attr.get("ticket_price"):
                        name = attr.get("name", "").lower()
                        if "博物馆" in name or "美术馆" in name or "历史" in name:
                            attr["ticket_price"] = 60  # 博物馆类价格较低
                        elif "公园" in name or "湖" in name or "山" in name:
                            attr["ticket_price"] = 30  # 公园类免费或低价
                        elif "寺庙" in name or "古建筑" in name:
                            attr["ticket_price"] = 45  # 宗教文化类中等价格
                        elif "动物园" in name or "水族馆" in name:
                            attr["ticket_price"] = 120  # 娱乐类价格较高
                        elif "游乐园" in name or "主题公园" in name:
                            attr["ticket_price"] = 180  # 游乐场价格最高
                        else:
                            # 其他景点随机价格 40-100元
                            import random
                            attr["ticket_price"] = random.randint(40, 100)

            # 使用真实天气数据覆盖 LLM 生成的天气
            try:
                weather_src = weather_raw
                if isinstance(weather_src, Msg):
                    weather_src = weather_src.content
                weather_list = json.loads(weather_src) if isinstance(weather_src, str) else []
            except Exception:
                weather_list = []

            normalized_weather = []
            for w in weather_list or []:
                normalized_weather.append(
                    {
                        "date": w.get("date", ""),
                        "day_weather": w.get("dayweather", "") or w.get("day_weather", ""),
                        "night_weather": w.get("nightweather", "") or w.get("night_weather", ""),
                        "day_temp": w.get("daytemp", 0) or w.get("day_temp", 0),
                        "night_temp": w.get("nighttemp", 0) or w.get("night_temp", 0),
                        "wind_direction": w.get("daywind", "") or w.get("wind_direction", ""),
                        "wind_power": w.get("daypower", "") or w.get("wind_power", ""),
                    }
                )

            if normalized_weather:
                data["weather_info"] = normalized_weather

            # 使用真实酒店数据优化每日住宿,避免每天都住同一家
            try:
                hotel_src = hotel_raw
                if isinstance(hotel_src, Msg):
                    hotel_src = hotel_src.content
                hotel_list = json.loads(hotel_src) if isinstance(hotel_src, str) else []
            except Exception:
                hotel_list = []

            normalized_hotels = []
            for h in hotel_list or []:
                hotel_obj = {
                    "name": h.get("name", ""),
                    "address": h.get("address", ""),
                    "price_range": h.get("price", "") or "",
                    "rating": h.get("rating", "") or "",
                    "distance": "",
                    "type": h.get("type", "") or "",
                    "estimated_cost": 0,
                }
                loc_str = h.get("location") or ""
                if isinstance(loc_str, str) and "," in loc_str:
                    try:
                        lng_s, lat_s = loc_str.split(",", 1)
                        lng = float(lng_s)
                        lat = float(lat_s)
                        hotel_obj["location"] = {"longitude": lng, "latitude": lat}
                    except Exception:
                        pass
                normalized_hotels.append(hotel_obj)

            days = data.get("days", []) or []
            if normalized_hotels and days:
                for idx, day in enumerate(days):
                    chosen = normalized_hotels[idx % len(normalized_hotels)]
                    day["hotel"] = chosen

            # 计算预算,避免全是0
            total_attractions = 0
            total_hotels = 0
            total_meals = 0
            total_transportation = 0

            days = data.get("days", []) or []

            for day in days:
                for attr in day.get("attractions", []) or []:
                    price = attr.get("ticket_price", 0)
                    total_attractions += int(price)

                if day.get("hotel"):
                    hotel = day["hotel"]
                    est = hotel.get("estimated_cost")
                    pr = (hotel.get("price_range") or "").strip()
                    if not est:
                        if "经济" in pr:
                            est = 300
                        elif "豪华" in pr:
                            est = 800
                        elif pr:
                            est = 500
                        else:
                            est = 400
                        hotel["estimated_cost"] = est
                    if not pr:
                        # 根据估算价格反推价格范围,避免前端看不到价格范围
                        try:
                            est_int = int(est or 0)
                        except Exception:
                            est_int = 0
                        if est_int <= 300:
                            pr = "经济型"
                        elif est_int <= 600:
                            pr = "中等"
                        else:
                            pr = "高档"
                        hotel["price_range"] = pr
                    total_hotels += int(est or 0)

                meals = day.get("meals", []) or []
                if not meals:
                    # 没有餐饮数据时,按每天3顿简单估算
                    total_meals += 3 * 50
                else:
                    for meal in meals:
                        mc = meal.get("estimated_cost")
                        if mc is None:
                            mc = 50
                            meal["estimated_cost"] = mc
                        total_meals += int(mc or 0)

                total_transportation += 50  # 每天交通预估

            if days:
                data["budget"] = {
                    "total_attractions": total_attractions,
                    "total_hotels": total_hotels,
                    "total_meals": total_meals,
                    "total_transportation": total_transportation,
                    "total": total_attractions + total_hotels + total_meals + total_transportation,
                }

            return TripPlan(**data)
        except Exception as e:
            print(f"⚠️  Parse error: {e}")
            return self._create_fallback_plan(request)

    def _create_fallback_plan(self, request: TripRequest) -> TripPlan:
        """Basic fallback so API doesn't crash"""
        from ..models.schemas import DayPlan, Attraction, Meal
        return TripPlan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            days=[],
            weather_info=[],
            overall_suggestions=f"System encountered an error. Please try again. (Request: {request.city})",
            budget={"total": 0}
        )

# Global Instance
_planner_instance = None

def get_trip_planner_agent() -> MultiAgentTripPlanner:
    global _planner_instance
    if _planner_instance is None:
        _planner_instance = MultiAgentTripPlanner()
    return _planner_instance


