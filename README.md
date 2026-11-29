# EMH Autoupdater

This is my server-based version of the EMH Autoupdater, which was originally developed entirely in Lua. The original version required the script maintainer to manually update the remote references after every game update that broke the script. I also included a somewhat "archive" of Remote Events, by version. Usually takes 0.4s per request

## What is this?

The EMH Autoupdater efficiently extracts RemoteEvents from client bytecode and retrieves usable RemoteEvent references and component IDs required for in-game interactions.

This replaces the inefficient approach used by other scripts, where the client has to decompile every script and identify the required remotes itself. By handling this process server-side, the workload on the client is significantly reduced.

## How to add new RemoteEvents

This guide explains how to identify and add new RemoteEvents to the autoupdater.

For this example, we'll find the RemoteEvent responsible for equipping tools.

### 1. Find the script containing the RemoteEvent

First, identify which client script handles the interaction you're looking for.

For example, tool equipping is handled by the inventory system, so the `InventoryController` is a good place to start.

### 2. Add the script to the client

Open `client.lua` and add a new entry to the script table.

Example:

```lua
{"inventoryController", LocalPlayer.PlayerScripts.Code.controllers.inventoryController},
```

Make sure to use the exact same script name on the server side.

### 3. Identify the RemoteEvent's position

If the script only contains one RemoteEvent call, you can skip directly to step 4.

If there are multiple RemoteEvent calls, you need to identify the position of the one you're looking for.

An easy way to do this is to copy the decompiled script into ChatGPT and ask:

> List the remote calls in the order they appear in the code and briefly explain what each one does.

ChatGPT will list the RemoteEvent calls in their order of appearance.

For example, in the `InventoryController`, equipping tools is RemoteEvent **#2**.

### 4. Extract the RemoteEvent

Depending on how many RemoteEvent calls the script contains, use one of the following functions:

- `getremote(code)` – Use this if you only need a single RemoteEvent.
- `getallremotes(code)[index]` – Use this if the script contains multiple RemoteEvent calls and you need a specific one.

Next, add the script to the main `try` block using the name you defined on the client.

Example:

```python
inventory = getallremotes(s["inventoryController"].d)
```

Here:

- `s["inventoryController"]` retrieves the script object from the script dictionary.
- `.d` accesses its decompiled code.
- `getallremotes()` extracts the RemoteEvents from that code.

### 5. Add the RemoteEvent to `maketable()`

`maketable()` generates the RemoteEvent table that will be returned to the client.

Add your extracted RemoteEvent as a new entry.

Example:

```python
{"name": "EquipRemoteEvent", "value": inventory[1], "remote": True},
```

The fields have the following purposes:

- **`name`** – The identifier used to access the RemoteEvent from your script.
- **`value`** – The extracted RemoteEvent reference. You can provide a direct `getremote()` result, a specific `getallremotes()` result, or the complete list and select an index in `maketable()`.
- **`remote`** – Specifies whether the entry should return the RemoteEvent instance reference or only its name. This was originally used for metatable-based remote blocking, but is somewhat obsolete since you can access `instance.Name` directly.

### 6. Access the RemoteEvent from your script

Once the entry has been added to `maketable()`, you can access it from your Lua script.

For example:

```lua
local config = loadstring(remotes)

config.EquipRemoteEvent:FireServer("Taser")
```

`EquipRemoteEvent` is the name you defined in `maketable()`.

### 7. Check for changes after game updates

Always verify your RemoteEvent references after every game update.

Developers may restructure their code, move RemoteEvent calls, or introduce new ones. This can change the order in which the events appear and cause previously working indices to point to different RemoteEvents.

If that happens, repeat the extraction process and update the corresponding entries in `maketable()`.
