from fastapi import FastAPI, status, HTTPException, Request
import socket
import os
import helpers, asyncio
from dataclasses import dataclass
from helpers import *
from pathlib import Path
from contextlib import asynccontextmanager
import aiohttp
import uvicorn
import json, base64
import subprocess
import time
import logging
import sys
import random
from logging.handlers import RotatingFileHandler
from aiohttp import ClientConnectorError, ClientOSError, ClientResponseError
from asyncio import TimeoutError as AsyncTimeoutError

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
MAX_CONCURRENT_DECOMPILES = int(os.getenv("MAX_CONCURRENT_DECOMPILES", "8"))
from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger("auto_updater")
logger.setLevel(logging.INFO)
_formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")

_file_handler = RotatingFileHandler(Path(__file__).parent / "requests.log", maxBytes=5_000_000, backupCount=3)
_file_handler.setFormatter(_formatter)
logger.addHandler(_file_handler)

_console_handler = logging.StreamHandler()
_console_handler.setFormatter(_formatter)
logger.addHandler(_console_handler)


pending: dict[str, dict[str, set[str]]] = {}

weather_by_version: dict[str, str] = {}
confirmed_outputs: dict[str, str] = {}




async def wait_for_medal_ready(timeout: float = 15.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout

    async with aiohttp.ClientSession() as client:
        while True:
            try:
                async with client.get(f"http://127.0.0.1:{port}") as response:
                    if response.status < 500:
                        return
            except (ClientConnectorError, ClientOSError, AsyncTimeoutError, OSError):
                pass

            if asyncio.get_running_loop().time() >= deadline:
                raise HTTPException(status_code=503, detail="Medal server did not become ready in time")

            await asyncio.sleep(0.25)

process = None
@asynccontextmanager

async def lifespan(app: FastAPI):
    global process
    global session

    session = aiohttp.ClientSession()
    if sys.platform == "linux": 
        process = subprocess.Popen(
            ["./medal", "serve", "-p", str(port)]
        )
    elif sys.platform == "win32":
        process = subprocess.Popen(["medal.exe", "serve", "-p", str(port)])
        
    await wait_for_medal_ready()

    yield
    if process is not None:
            process.kill()
    await session.close()


@dataclass    
class Script:
    name: str
    d: str # decompiled
    all = []

    def __post_init__(self):
        Script.all.append(self)
    @classmethod
    def get(cls, name: str):
        return next((script for script in cls.all if script.name == name), None)

app = FastAPI(lifespan=lifespan, docs_url=None,redoc_url=None,openapi_url=None,)




decompile_cache: dict[str, str] = {}


async def decompile_script(client: aiohttp.ClientSession, name: str, b64: str) -> Script:
    cached = decompile_cache.get(b64)
    if cached is not None:
        return Script(name, cached)

    bytecode = base64.b64decode(b64)
    script_started_at = time.perf_counter()

    last_error = None
    for attempt in range(5):
        try:
            async with client.post(
                f"http://127.0.0.1:{port}/luau/decompile",
                data=bytecode,
                headers={
                    "Content-Type": "application/octet-stream",
                },
            ) as response:
                response.raise_for_status()
                script = Script(name, await response.text())
                decompile_cache[b64] = script.d

            elapsed = time.perf_counter() - script_started_at
            return script
        except (ClientConnectorError, ClientOSError, ClientResponseError, AsyncTimeoutError, ConnectionResetError, OSError) as exc:
            last_error = exc
            await asyncio.sleep(0.25 * (attempt + 1))

    elapsed = time.perf_counter() - script_started_at
    raise HTTPException(status_code=502, detail=f"Failed to decompile {name} after {elapsed:.2f}s: {last_error}")


def client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")

@app.post("/process")
async def processbytecode(request: Request):
    started = time.perf_counter()
    ip = client_ip(request)
    content = await request.body()
    if content == None:
        raise HTTPException(status_code=400, detail="Bad Request")
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        logger.warning("ip=%s invalid JSON body", ip)
        raise HTTPException(status_code=400, detail="invalid JSON body")
    version = data.pop("version", None)
    if not version:
        logger.warning("ip=%s missing version", ip)
        raise HTTPException(status_code=400, detail="version is required")
    weather = data.pop("weather", None)

    logger.info("ip=%s version=%s weather=%s scripts=%d request received",
                ip, version, weather is not None, len(data))
    if os.environ.get("VERSION_CACHE", "True").lower() == "true":
        confirmed = load_version(version)
    else:
        confirmed = None
        
    if confirmed is not None:
        logger.info("ip=%s version=%s, returning cached output", ip, version)
        return {"success": "200", "output": confirmed}

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_DECOMPILES)

    async def bounded_decompile(name: str, b64: str):
        async with semaphore:
            return await decompile_script(session, name, b64)


    scripts = await asyncio.gather(
        *(bounded_decompile(name, b64) for name, b64 in data.items())
    )

    s = {script.name: script for script in scripts}
    try:
        helpers.functionfoldername = functionfolder(s["globalNetworking"].d)
        helpers.eventfoldername = eventfolder(s["globalNetworking"].d)
        silenteventid = getremote(s["projectileController"].d)
        tasereventid = getremote(s["taserTool"].d)
        throwableeventid = getremote(s["throwableTool"].d)
        puncheventid = getremote(s["characterFists"].d)
        building = getallremotes(s["buildingSystem"].d)[1]
        radargunid = getremote(s["radarGunTool"].d)
        wanted = getallremotes(s["wantedController"].d)[1]
        vehicledestructable = getremote(s["vehicleHealth"].d)
        lamp = getremote(s["vehicleDestructible"].d)
        forcereset = getremote(s["downedDisplay"].d)
        itemstoresell = getallremotes(s["itemStore"].d)[1]
        shiftstart = getremote(s["shiftMenu"].d)
        dealershipspawn = getallremotes(s["dealership"].d)[1]
        policeunlock = getallremotes(s["dealership"].d)[0]
        reload = getallremotes(s["clientFirearmTool"].d)[1]
        networksyncid  = getconnectremote(s["networkSynchronizationController"].d)
        anticheatremotes = getallremotes(s["antiCheatController"].d)
        IncomingPlayerInfoServerEvent = getconnectremote(s["playerDataController"].d)
        IncomingPrivateServerEvent = getconnectremote(s["reservedServerDataController"].d)
        happyendinfinitestamina = getconnectremote(s["characterStaminaController"].d)
        handcuff = searchcomponent(s["handcuffsInteractable"].d)
        buy = getallremotes(s["itemStore"].d)[0]
        unhold = getallremotes(s["cuffingSystem"].d)[0]
        inventory = getallremotes(s["inventoryController"].d)
        item = searchcomponent(s["itemCollectInteractable"].d)
        money = searchcomponent(s["moneyDropInteractable"].d)
        seat = searchcomponent(s["driveSeatInteractable"].d)
        interact = getconnectremote(s["interactable"].d)
        bankmoney = searchcomponent(s["moneyCollectInteractable"].d)
        enter_join_code_functions = getallfunctions(s["enterJoinCode"].d)
        if len(enter_join_code_functions) < 2:
            raise ValueError(f"failed to extract client functions: {enter_join_code_functions!r}")
        reqrsd, joinrsd = enter_join_code_functions[:2]
    except (IndexError, KeyError, ValueError) as e:
        logger.warning("ip=%s version=%s extraction failed: %r", ip, version, e)
        raise HTTPException(status_code=422, detail=f"failed to extract remotes: {e}")

    if weather is not None:
        weather_by_version[version] = weather
    else:
        weather = weather_by_version.get(version)

    output = maketable([
    {"name": "SilentAimRemote", "value": silenteventid, "remote": True},
    {"name": "TeaserShootRemoteEvent", "value": tasereventid, "remote": True},
    {"name": "WerfRemoteEvent", "value": throwableeventid, "remote": True},
    {"name": "PunchRemoteEvent", "value": puncheventid, "remote": True},
    {"name": "RadarFarm", "value": radargunid, "remote": True},
    {"name": "LampDamageEvent", "value": lamp, "remote": True},
    {"name": "VehicleDamageEvent", "value": vehicledestructable, "remote": False},
    {"name": "ForceReset", "value": forcereset, "remote": True},
    {"name": "EquipRemoteEvent", "value": inventory[1], "remote": True},
    {"name": "HideInventoryChanged", "value": inventory[0], "remote": False},
    {"name": "fireBombRemoteEvent", "value": inventory[2], "remote": True},
    {"name": "robRemoteEvent", "value": interact, "remote": True},
    {"name": "Reload", "value": reload, "remote": True},
    {"name": "sellRemoteEvent", "value": itemstoresell, "remote": True},
    {"name": "sellFarmShop", "value": itemstoresell, "remote": True},
    {"name": "sellToolShop", "value": itemstoresell, "remote": True},
    {"name": "sellFuelStation", "value": itemstoresell, "remote": True},
    {"name": "buyRemoteEvent", "value": buy, "remote": True},
    {"name": "PoliceShift", "value": shiftstart, "remote": True},
    {"name": "PoliceSpawnVehicle", "value": dealershipspawn, "remote": True},
    {"name": "PoliceUnlock", "value": policeunlock, "remote": True},
    {"name": "Unhold", "value": unhold, "remote": True},
    {"name": "IncomingServerTick", "value": networksyncid, "remote": True},
    {"name": "BuildingDelete", "value": building, "remote": True},
    {"name": "anticheat1", "value": anticheatremotes[0], "remote": False},
    {"name": "anticheat2", "value": anticheatremotes[1], "remote": False},
    {"name": "anticheat3", "value": anticheatremotes[2], "remote": False},
    {"name": "anticheat4", "value": anticheatremotes[3], "remote": False},
    {"name": "moneycollectionReg", "value": money, "remote": False},
    {"name": "moneycollection", "value": bankmoney, "remote": False},
    {"name": "itemcollection", "value": item, "remote": False},
    {"name": "cuff", "value": handcuff, "remote": False},
    {"name": "seat", "value": seat},
    {"name": "InfStamina", "value": happyendinfinitestamina, "remote": True},
    {"name": "IncomingPlayerInfoServerEvent", "value": IncomingPlayerInfoServerEvent, "remote": True},
    {"name": "IncomingPrivateServerEvent", "value": IncomingPrivateServerEvent, "remote": True},
    {"name": "WantedData", "value": wanted, "remote": True},
    {"name": "Weather", "value": weather, "remote": True},
    {"name": "Version", "value": version, "remote": False},
    {"name": "RequestReservedServerData", "value": reqrsd, "function": True},
    {"name": "JoinReservedServer", "value": joinrsd, "function": True}
])
    elapsed = time.perf_counter() - started
    if weather is None:
        logger.info("ip=%s version=%s weather unresolved, returning best-effort output without saving", ip, version)
        return {"success": "200", "output": output}
    if os.environ.get("VERSION_CACHE", "True").lower() == "true":
        helpers.save_version(version=version, output=output)
    
    logger.info(f"ip=%s version=%s processed successfully {elapsed:.2f}s", ip, version)
    return {"success": "200", "output": output}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "4943")))