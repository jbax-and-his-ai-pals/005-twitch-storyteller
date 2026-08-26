extends Control

const SERVER_URL := "ws://127.0.0.1:8765"
const RECONNECT_DELAY_SECONDS := 2.0

@onready var status_label: Label = $MarginContainer/VBoxContainer/StatusLabel
@onready var scene_label: Label = $MarginContainer/VBoxContainer/SceneLabel
@onready var narrative_label: RichTextLabel = $MarginContainer/VBoxContainer/NarrativeLabel
@onready var emotion_label: Label = $MarginContainer/VBoxContainer/EmotionLabel
@onready var image_texture_rect: TextureRect = $MarginContainer/VBoxContainer/ImageTextureRect
@onready var suggested_actions_label: RichTextLabel = $MarginContainer/VBoxContainer/SuggestedActionsLabel
@onready var next_scene_button: Button = $MarginContainer/VBoxContainer/ButtonRow/NextSceneButton
@onready var reconnect_button: Button = $MarginContainer/VBoxContainer/ButtonRow/ReconnectButton

var socket: WebSocketPeer = WebSocketPeer.new()
var last_state: int = WebSocketPeer.STATE_CLOSED
var reconnect_timer: SceneTreeTimer
var has_completed_handshake: bool = false


func _ready() -> void:
    next_scene_button.pressed.connect(_on_next_scene_pressed)
    reconnect_button.pressed.connect(_on_reconnect_pressed)
    next_scene_button.disabled = true
    connect_to_server()


func _process(_delta: float) -> void:
    socket.poll()

    var state: int = socket.get_ready_state()
    if state != last_state:
        _update_connection_label(state)
        last_state = state

    if state == WebSocketPeer.STATE_OPEN:
        while socket.get_available_packet_count() > 0:
            var raw_message: String = socket.get_packet().get_string_from_utf8()
            _handle_payload(raw_message)
    elif state == WebSocketPeer.STATE_CLOSED and has_completed_handshake:
        has_completed_handshake = false
        next_scene_button.disabled = true
        _schedule_reconnect()


func connect_to_server() -> void:
    socket = WebSocketPeer.new()
    var error: int = socket.connect_to_url(SERVER_URL)
    if error != OK:
        status_label.text = "Connection failed: %s" % error_string(error)
        _schedule_reconnect()
        return

    status_label.text = "Connecting to %s" % SERVER_URL


func _schedule_reconnect() -> void:
    if reconnect_timer != null:
        return

    status_label.text = "Disconnected. Reconnecting in %.1fs..." % RECONNECT_DELAY_SECONDS
    reconnect_timer = get_tree().create_timer(RECONNECT_DELAY_SECONDS)
    reconnect_timer.timeout.connect(_on_reconnect_timeout)


func _on_reconnect_timeout() -> void:
    reconnect_timer = null
    connect_to_server()


func _update_connection_label(state: int) -> void:
    match state:
        WebSocketPeer.STATE_CONNECTING:
            status_label.text = "Connecting to %s" % SERVER_URL
        WebSocketPeer.STATE_OPEN:
            status_label.text = "Connected. Waiting for handshake..."
            _send_message(
                {
                    "type": "hello",
                    "client_name": "godot_storyteller_client",
                }
            )
        WebSocketPeer.STATE_CLOSING:
            status_label.text = "Closing connection..."
        WebSocketPeer.STATE_CLOSED:
            if reconnect_timer == null:
                status_label.text = "Disconnected"


func _handle_payload(raw_message: String) -> void:
    var parsed: Variant = JSON.parse_string(raw_message)
    if typeof(parsed) != TYPE_DICTIONARY:
        status_label.text = "Invalid payload"
        return

    var payload: Dictionary = parsed
    var message_type: String = str(payload.get("type", ""))
    match message_type:
        "status":
            status_label.text = str(payload.get("message", "Status update received."))
        "story_update":
            has_completed_handshake = true
            next_scene_button.disabled = false
            _render_story_update(payload)
        "pong":
            status_label.text = "Server heartbeat OK"
        _:
            status_label.text = "Unhandled payload type: %s" % message_type


func _render_story_update(payload: Dictionary) -> void:
    var sequence_id: String = str(payload.get("sequence_id", "-"))
    var scene_id: String = str(payload.get("scene_id", "-"))
    var narrative_text: String = str(payload.get("narrative_text", "Missing narrative_text"))
    var emotion: String = str(payload.get("tts_emotion_tag", "-"))
    var image_base64: String = str(payload.get("image_base64", ""))
    var suggested_actions: Array = payload.get("suggested_actions", [])

    scene_label.text = "Scene %s: %s" % [sequence_id, scene_id]
    narrative_label.text = narrative_text
    emotion_label.text = "Emotion: %s" % emotion
    suggested_actions_label.text = _format_actions(suggested_actions)

    if image_base64.is_empty():
        status_label.text = "Payload missing image"
        return

    var image_bytes: PackedByteArray = Marshalls.base64_to_raw(image_base64)
    if image_bytes.is_empty():
        status_label.text = "Image decode failed"
        return

    var image: Image = Image.new()
    var load_error: int = image.load_png_from_buffer(image_bytes)
    if load_error != OK:
        status_label.text = "PNG parse failed: %s" % error_string(load_error)
        return

    image_texture_rect.texture = ImageTexture.create_from_image(image)
    status_label.text = "Story update received"


func _format_actions(actions: Array) -> String:
    if actions.is_empty():
        return "Suggested actions: none"

    var lines: PackedStringArray = ["Suggested actions:"]
    for action: Variant in actions:
        lines.append("- %s" % str(action))
    return "\n".join(lines)


func _send_message(payload: Dictionary) -> void:
    if socket.get_ready_state() != WebSocketPeer.STATE_OPEN:
        return

    socket.send_text(JSON.stringify(payload))


func _on_next_scene_pressed() -> void:
    _send_message({"type": "request_scene"})


func _on_reconnect_pressed() -> void:
    if reconnect_timer != null:
        reconnect_timer = null
    has_completed_handshake = false
    next_scene_button.disabled = true
    socket.close()
    connect_to_server()
