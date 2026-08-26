# AI-Powered Twitch Storyteller Engine

This repository now contains a runnable vertical-slice prototype for the Python orchestrator and a Godot test client.

## What is implemented

- A Python `asyncio` WebSocket server with a tiny JSON message protocol
- A scripted three-scene demo loop with hardcoded narrative, emotion tags, and placeholder images
- A Godot 4 client that handshakes with the server, requests scenes, reconnects automatically, and renders text plus suggested actions

## Project layout

- `orchestrator/server.py`: prototype WebSocket orchestrator
- `orchestrator/requirements.txt`: Python dependencies for the prototype
- `godot/project.godot`: Godot project file
- `godot/scenes/main.tscn`: basic UI scene
- `godot/scripts/main.gd`: WebSocket client logic

## Run the Python server

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r orchestrator/requirements.txt
```

3. Start the server:

```bash
python orchestrator/server.py
```

The server listens on `ws://127.0.0.1:8765`.

## Run the Godot client

1. Open the `godot` folder in Godot 4.
2. Run the project.
3. The client will connect to the local WebSocket server and request the first demo scene automatically.
4. Press `Next Scene` to advance through the scripted story loop.

## Current assumptions

- The image payloads are tiny placeholder PNGs embedded directly in the server source.
- The protocol currently supports `hello`, `request_scene`, `ping`, `status`, `pong`, and `story_update`.
- Twitch, LLM, memory, TTS, and ComfyUI integration are still intentionally deferred for the next phases.
