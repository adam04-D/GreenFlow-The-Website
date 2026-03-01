import asyncio
import json
import random
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

async def generate_telemetry():
    lights_state = "NS_GREEN" 
    ticks = 0
    carbon = 120.5
    ambulance_countdown = 0
    
    while True:
        # High-frequency stream (2.5 updates per second)
        await asyncio.sleep(0.4) 
        ticks += 1
        
        # Traffic light cycle (switch every ~10s = 25 ticks)
        if ticks % 25 == 0 and ambulance_countdown <= 0:
            lights_state = "EW_GREEN" if lights_state == "NS_GREEN" else "NS_GREEN"
            
        # Random ambulance event (~ every 60 seconds = 150 ticks)
        if random.random() < 0.015 and ambulance_countdown <= 0:
            ambulance_countdown = 30 # Lasts for 30 ticks (12 seconds)
            
        ambulance_active = ambulance_countdown > 0
        if ambulance_active:
            ambulance_countdown -= 1
        
        carbon += random.uniform(0.01, 0.05)

        # Base saturation based on light state (red = building up, green = clearing)
        base_ns_sat = random.randint(15, 30) if lights_state == "NS_GREEN" else random.randint(65, 95)
        base_ew_sat = random.randint(15, 30) if lights_state == "EW_GREEN" else random.randint(65, 95)
        
        # Override rules for ambulance
        if ambulance_active:
            lights = {
                "north": "red",
                "south": "red",
                "east": "red",
                "west": "green" # Priority lane sweeps green
            }
            # Priority lane clears
            base_ew_sat = 15
        else:
            lights = {
                "north": "green" if lights_state == "NS_GREEN" else "red",
                "south": "green" if lights_state == "NS_GREEN" else "red",
                "east": "green" if lights_state == "EW_GREEN" else "red",
                "west": "green" if lights_state == "EW_GREEN" else "red",
            }
            
        payload = {
            "lanes": {
                "north": {"saturation": min(100, max(0, base_ns_sat + random.randint(-8, 8)))},
                "south": {"saturation": min(100, max(0, base_ns_sat + random.randint(-8, 8)))},
                "east": {"saturation": min(100, max(0, base_ew_sat + random.randint(-8, 8)))},
                "west": {"saturation": min(100, max(0, base_ew_sat + random.randint(-8, 8)))}
            },
            "lights": lights,
            "ambulance_active": ambulance_active,
            "stats": {
                "carbon_saved": round(carbon, 2)
            }
        }
        yield payload

@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    await websocket.accept()
    generator = generate_telemetry()
    try:
        async for payload in generator:
            await websocket.send_json(payload)
    except WebSocketDisconnect:
        print("Telemetry client disconnected")
    except Exception as e:
        print(f"Error during stream: {e}")

if __name__ == "__main__":
    print("Starting GreenFlow Telemetry Node...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
