import asyncio
import json
import logging
from dataclasses import asdict, dataclass
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed


HOST = "127.0.0.1"
PORT = 8765

# Tiny placeholder PNG assets for the demo loop. These can be swapped out for
# real generated images once the image pipeline exists.
IMAGE_RUNE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "/x8AAwMCAO+aK1cAAAAASUVORK5CYII="
)
IMAGE_GLOW = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR42mNk"
    "+M/wHwAFAAH/e+m+7wAAAABJRU5ErkJggg=="
)
IMAGE_ASH = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR42mNk"
    "YGD4DwABBAEAAP8B/wAAAABJRU5ErkJggg=="
)


@dataclass(slots=True)
class StoryBeat:
    scene_id: str
    narrative_text: str
    tts_emotion_tag: str
    image_base64: str
    suggested_actions: list[str]


@dataclass(slots=True)
class ClientSession:
    client_name: str
    next_story_index: int = 0


DEMO_STORY: list[StoryBeat] = [
    StoryBeat(
        scene_id="ruined_hall",
        narrative_text=(
            "Torchlight flickers across the ruined hall. A cracked obsidian arch "
            "leans over a voting pedestal etched with old battle prayers."
        ),
        tts_emotion_tag="tense",
        image_base64=IMAGE_RUNE,
        suggested_actions=[
            "!inspect arch",
            "!touch pedestal",
            "!listen at the door",
        ],
    ),
    StoryBeat(
        scene_id="whispering_door",
        narrative_text=(
            "The iron door trembles under distant chanting. Dust lifts from the "
            "frame as if something on the far side has heard the crowd's choice."
        ),
        tts_emotion_tag="neutral",
        image_base64=IMAGE_GLOW,
        suggested_actions=[
            "!open door",
            "!brace for ambush",
            "!retreat to the stairs",
        ],
    ),
    StoryBeat(
        scene_id="ember_map",
        narrative_text=(
            "An ember-lit map blooms across the floor, sketching tunnels toward "
            "a buried throne. Every glowing path looks just unstable enough to "
            "become a great Twitch idea."
        ),
        tts_emotion_tag="joyful",
        image_base64=IMAGE_ASH,
        suggested_actions=[
            "!take left tunnel",
            "!take center tunnel",
            "!mark the map and regroup",
        ],
    ),
]


def build_story_payload(story_beat: StoryBeat, sequence_id: int) -> dict[str, Any]:
    return {
        "type": "story_update",
        "sequence_id": sequence_id,
        "scene_id": story_beat.scene_id,
        "narrative_text": story_beat.narrative_text,
        "tts_emotion_tag": story_beat.tts_emotion_tag,
        "image_base64": story_beat.image_base64,
        "suggested_actions": story_beat.suggested_actions,
    }


def build_status_payload(message: str, session: ClientSession | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": "status",
        "message": message,
    }
    if session is not None:
        payload["client_name"] = session.client_name
        payload["next_story_index"] = session.next_story_index
    return payload


async def send_json(connection: ServerConnection, payload: dict[str, Any]) -> None:
    await connection.send(json.dumps(payload))


async def send_story_update(connection: ServerConnection, session: ClientSession) -> None:
    story_index = session.next_story_index % len(DEMO_STORY)
    story_beat = DEMO_STORY[story_index]
    payload = build_story_payload(story_beat, sequence_id=session.next_story_index + 1)

    await send_json(connection, payload)
    logging.info(
        "Sent story_update scene=%s sequence=%s to %s",
        story_beat.scene_id,
        payload["sequence_id"],
        session.client_name,
    )
    session.next_story_index += 1


async def handle_message(
    connection: ServerConnection,
    session: ClientSession,
    raw_message: str,
) -> None:
    try:
        message = json.loads(raw_message)
    except json.JSONDecodeError:
        await send_json(connection, build_status_payload("Received invalid JSON.", session))
        return

    message_type = message.get("type")
    if message_type == "hello":
        requested_name = str(message.get("client_name", "")).strip()
        if requested_name:
            session.client_name = requested_name

        await send_json(
            connection,
            build_status_payload(
                f"Handshake complete for {session.client_name}.",
                session,
            ),
        )
        await send_story_update(connection, session)
        return

    if message_type == "request_scene":
        await send_story_update(connection, session)
        return

    if message_type == "ping":
        await send_json(connection, {"type": "pong"})
        return

    await send_json(
        connection,
        build_status_payload(f"Unhandled message type: {message_type}", session),
    )


async def handle_client(connection: ServerConnection) -> None:
    remote_address = f"{connection.remote_address}"
    session = ClientSession(client_name=f"godot@{remote_address}")
    logging.info("Client connected: %s", remote_address)

    try:
        await send_json(
            connection,
            build_status_payload("Connected to orchestrator demo server.", session),
        )

        async for raw_message in connection:
            logging.info("Received from %s: %s", session.client_name, raw_message)
            await handle_message(connection, session, raw_message)
    except ConnectionClosed:
        logging.info("Client closed connection: %s", session.client_name)
    except Exception:
        logging.exception("Connection error with %s", session.client_name)
    finally:
        logging.info("Client disconnected: %s", session.client_name)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    logging.info("Loaded %s demo story beats", len(DEMO_STORY))
    for beat in DEMO_STORY:
        logging.debug("Loaded scene: %s", asdict(beat))

    logging.info("Starting orchestrator skeleton on ws://%s:%s", HOST, PORT)
    async with serve(handle_client, HOST, PORT):
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Server stopped")
