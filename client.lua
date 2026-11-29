local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")

local LocalPlayer = Players.LocalPlayer
local PlayerGui = LocalPlayer:WaitForChild("PlayerGui")

function getinstancepath(instance)
    local rs = game:GetService("ReplicatedStorage")
    local path = {}
    
    local current = instance
    while current and current ~= rs do
        table.insert(path, 1, current.Name)
        current = current.Parent
    end

    local output = 'game:GetService("ReplicatedStorage")'

    for _, name in ipairs(path) do
        output = output .. string.format('["%s"]', name)
    end

    return output
end

local function getGameVersion()
    for _, obj in ipairs(PlayerGui:GetDescendants()) do
        if obj:IsA("TextLabel")
            and obj.AnchorPoint == Vector2.new(1, 1)
            and obj.Position == UDim2.new(0.995, 0, 0.995, 0)
            and obj.Size == UDim2.new(0.2, 0, 0.02, 0) then

            local version = obj.Text:match("(%d+%.%d+%.%d+)")
            if version then
                return version
            end
        end
    end

    return "unknown"
end

local scripts = {
    {"globalNetworking", game:GetService("ReplicatedStorage").Code.modules.globalNetworking},
    {"projectileController", LocalPlayer.PlayerScripts.Code.controllers.projectile.projectileController},
    {"taserTool", game:GetService("ReplicatedStorage").Code.components.tools.taserTool},
    {"throwableTool", game:GetService("ReplicatedStorage").Code.components.tools.throwableTool},
    {"characterFists", game:GetService("ReplicatedStorage").Code.components.character.characterFists},
    {"buildingSystem", game:GetService("StarterPlayer").StarterPlayerScripts.Code.layout.guis.buildingSystem},
    {"radarGunTool", game:GetService("ReplicatedStorage").Code.components.tools.radarGunTool},
    {"wantedController", LocalPlayer.PlayerScripts.Code.controllers.wantedController},
    {"vehicleHealth", game:GetService("ReplicatedStorage").Code.components.vehicle.vehicleHealth},
    {"vehicleDestructible", game:GetService("ReplicatedStorage").Code.components.destructible.vehicleDestructible},
    {"downedDisplay", game:GetService("StarterPlayer").StarterPlayerScripts.Code.layout.guis.downedDisplay},
    {"itemStore", game:GetService("StarterPlayer").StarterPlayerScripts.Code.layout.guis.itemStore},
    {"shiftMenu", LocalPlayer.PlayerScripts.Code.layout.guis.shiftMenu},
    {"dealership", game:GetService("StarterPlayer").StarterPlayerScripts.Code.layout.guis.dealership},
    {"clientFirearmTool", LocalPlayer.PlayerScripts.Code.components.firearm.clientFirearmTool},
    {"networkSynchronizationController", LocalPlayer.PlayerScripts.Code.controllers.networkSynchronizationController},
    {"antiCheatController", LocalPlayer.PlayerScripts.Code.controllers.antiCheatController},
    {"playerDataController", game:GetService("StarterPlayer").StarterPlayerScripts.Code.controllers.playerDataController},
    {"reservedServerDataController", LocalPlayer.PlayerScripts.Code.controllers.reservedServerDataController},
    {"characterStaminaController", game:GetService("StarterPlayer").StarterPlayerScripts.Code.controllers.character.characterStaminaController},
    {"handcuffsInteractable", game:GetService("ReplicatedStorage").Code.components.interactables.handcuffsInteractable},
    {"cuffingSystem", LocalPlayer.PlayerScripts.Code.layout.guis.cuffingSystem},
    {"inventoryController", LocalPlayer.PlayerScripts.Code.controllers.inventoryController},
    {"moneyCollectInteractable", game:GetService("ReplicatedStorage").Code.components.interactables.moneyCollectInteractable},
    {"itemCollectInteractable", game:GetService("ReplicatedStorage").Code.components.interactables.itemCollectInteractable},
    {"moneyDropInteractable", game:GetService("ReplicatedStorage").Code.components.interactables.moneyDropInteractable},
    {"driveSeatInteractable", game:GetService("ReplicatedStorage").Code.components.interactables.driveSeatInteractable},
    {"interactable", game:GetService("ReplicatedStorage").Code.components.interactables.interactable},
    {"enterJoinCode", game:GetService("StarterPlayer").StarterPlayerScripts.Code.layout.components.apps.serverApp.enterJoinCode}
}

local weatherpath

local ok, result = pcall(function()
    return getinstancepath(
        require(game:GetService("ReplicatedStorage").Code.assets.values).default.Weather
    )
end)

if ok then
    weatherpath = result
else
    weatherpath = nil
end

local archive = {
    version = getGameVersion(),
    weather = weatherpath
}

for _, entry in ipairs(scripts) do
    local name, obj = entry[1], entry[2]

    local ok, bytecode = pcall(getscriptbytecode, obj)
    if ok and bytecode then
        archive[name] = crypt.base64encode(bytecode)
    else
        warn(("Failed to dump %s"):format(name))
    end
end

local encoded = HttpService:JSONEncode(archive)

local response = request({
    Url = "http://localhost:4943/process",
    Method = "POST",
    Headers = {
        ["Content-Type"] = "application/json"
    },
    Body = encoded
})
config = loadstring(HttpService:JSONDecode(response.Body).output)()
print(config.EquipRemoteEvent:GetFullName())