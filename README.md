# EMH Autoupdater

The EMH Autoupdater is a server-based version of my original and private Lua implementation, which required the script maintainer to manually update remote references after every game update that broke compatibility.

The new implementation moves the extraction process to the server, significantly reducing the workload on the client.

It also includes an archive of RemoteEvents organized by game version, allowing previously extracted references to be retained and accessed.

**Average response time:** ~0.4 seconds per request.

## What is this?

The EMH Autoupdater extracts RemoteEvent references from client bytecode and provides the corresponding identifiers and component IDs used by the project.

Traditionally, scripts handled this process entirely on the client by decompiling multiple scripts and identifying the required references themselves. This can be performance-heavy and unnecessarily increases client workload.

By moving the extraction process server-side, the client no longer needs to perform the entire extraction process locally.

## How to use

### Requirements

- Python (version specified in `.python-version`)
- [uv](https://docs.astral.sh/uv/)

### Installation

Clone the repository:

```bash
git clone https://github.com/getvortex/auto_updater.git
cd auto_updater
```

Install the dependencies:

```bash
uv sync --locked
```

### Configuration

The application is configured through environment variables in `.env`.

| Variable | Description | Default |
|---|---|---|
| `VERSION_CACHE` | Enables or disables version caching. | `false` |
| `MAX_CONCURRENT_DECOMPILES` | Maximum concurrent decompilation tasks. | `8` |
| `PORT` | Server listening port. | `4943` |

### Starting the server

Start the application using:

```bash
uv run main.py
```

Once the server is running, execute `client.lua` to test the server.

If everything is working correctly, it should print the full instance path of the `EquipRemoteEvent`.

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

## RemoteEvent Archive

The autoupdater also maintains an archive of extracted RemoteEvents organized by game version.


