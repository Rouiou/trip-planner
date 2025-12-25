"""Amap Service Wrapper"""

from typing import List, Dict, Any, Optional
import json
from ..models.schemas import Location, POIInfo, WeatherInfo
from ..utils.mcp_wrapper import (
    mcp_amap_text_search, 
    mcp_amap_weather, 
    mcp_amap_geocode, 
    mcp_amap_route,
    mcp_amap_poi_detail,
    ServiceExecStatus
)

class AmapService:
    """Amap Service wrapper using simplified MCP functions"""
    
    def __init__(self):
        pass
    
    def search_poi(self, keywords: str, city: str, citylimit: bool = True) -> List[POIInfo]:
        try:
            res = mcp_amap_text_search(keywords, city)
            if res.status == ServiceExecStatus.SUCCESS:
                # Parse to POIInfo list
                pois = json.loads(res.content)
                return [POIInfo(**p) if isinstance(p, dict) else p for p in pois] # simplified mapping
                # Ideally map dict to POIInfo fields
            return []
        except Exception as e:
            print(f"Error searching POI: {e}")
            return []
    
    def get_weather(self, city: str) -> List[WeatherInfo]:
        try:
            res = mcp_amap_weather(city)
            if res.status == ServiceExecStatus.SUCCESS:
                return json.loads(res.content) 
            return []
        except Exception as e:
            print(f"Error getting weather: {e}")
            return []
            
    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking"
    ) -> Dict[str, Any]:
        try:
            # Need to geocode first if addresses are passed, because route API needs coords?
            # Or reliance on frontend sending coords?
            # Let's try geocoding if addresses look like text.
            
            # Simple geocode helper
            def get_loc(addr, city):
                geo = mcp_amap_geocode(addr, city)
                if geo.status == ServiceExecStatus.SUCCESS:
                    g = json.loads(geo.content)
                    return g.get("location") # "lon,lat"
                return None
            
            origin_loc = get_loc(origin_address, origin_city)
            dest_loc = get_loc(destination_address, destination_city)
            
            if not origin_loc or not dest_loc:
                return {"error": "Could not geocode addresses"}
                
            res = mcp_amap_route(origin_loc, dest_loc, route_type, origin_city, destination_city)
            if res.status == ServiceExecStatus.SUCCESS:
                return json.loads(res.content)
            return {}
        except Exception as e:
            print(f"Error planning route: {e}")
            return {}

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        try:
            res = mcp_amap_geocode(address, city)
            if res.status == ServiceExecStatus.SUCCESS:
                data = json.loads(res.content)
                loc_str = data.get("location", "0,0")
                lon, lat = map(float, loc_str.split(","))
                return Location(longitude=lon, latitude=lat)
            return None
        except Exception as e:
             print(f"Error geocoding: {e}")
             return None

    def get_poi_detail(self, poi_id: str) -> Dict[str, Any]:
        try:
            res = mcp_amap_poi_detail(poi_id)
            if res.status == ServiceExecStatus.SUCCESS:
                return json.loads(res.content)
            return {}
        except Exception:
            return {}


_amap_service = None

def get_amap_service() -> AmapService:
    global _amap_service
    if _amap_service is None:
        _amap_service = AmapService()
    return _amap_service
