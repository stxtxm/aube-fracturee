extends Node
## Autoload « Audio » : effets sonores (pool polyphonique), musique en fondu
## enchaîné, ambiance en boucle. Les sons sont référencés par id :
##   assets/audio/sfx/<id>.wav    assets/audio/music/<id>.ogg
## Un id absent est ignoré silencieusement (avertissement unique).

const SFX_PATH := "res://assets/audio/sfx/%s.wav"
const MUSIC_PATH := "res://assets/audio/music/%s.ogg"
const SFX_VOICES := 10

var current_music := ""
var current_ambience := ""
var _sfx: Array[AudioStreamPlayer] = []
var _next_voice := 0
var _music_players: Array[AudioStreamPlayer] = []
var _active_music := 0
var _ambience: AudioStreamPlayer
var _rain: AudioStreamPlayer
var _cache: Dictionary = {}
var _missing: Dictionary = {}
var _music_tween: Tween
var _duck_tween: Tween
var _music_db := 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_ensure_bus("Music")
	_ensure_bus("SFX")
	for i in SFX_VOICES:
		_sfx.append(_player("SFX"))
	for i in 2:
		_music_players.append(_player("Music"))
	_ambience = _player("SFX")
	_rain = _player("SFX")
	_apply_volumes()
	Settings.changed.connect(func(_key: String) -> void: _apply_volumes())


func play_sfx(id: String, pitch: float = 1.0, volume_db: float = 0.0) -> void:
	var stream := _stream(SFX_PATH % id, false)
	if stream == null:
		return
	# Prend une voix libre, sinon la plus ancienne (round-robin).
	var voice: AudioStreamPlayer = null
	for i in SFX_VOICES:
		var candidate := _sfx[(_next_voice + i) % SFX_VOICES]
		if not candidate.playing:
			voice = candidate
			break
	if voice == null:
		voice = _sfx[_next_voice]
	_next_voice = (_next_voice + 1) % SFX_VOICES
	voice.stream = stream
	voice.pitch_scale = clampf(pitch, 0.25, 4.0)
	voice.volume_db = volume_db
	voice.play()


## Joue un jingle (victoire, objet obtenu…) en baissant la musique le temps qu'il dure.
func jingle(id: String) -> void:
	var stream := _stream(SFX_PATH % id, false)
	if stream == null:
		return
	play_sfx(id)
	if _duck_tween != null and _duck_tween.is_valid():
		_duck_tween.kill()
	var player := _music_players[_active_music]
	_duck_tween = create_tween()
	_duck_tween.tween_property(player, "volume_db", _music_db - 16.0, 0.15)
	_duck_tween.tween_interval(maxf(stream.get_length() - 0.4, 0.2))
	_duck_tween.tween_property(player, "volume_db", _music_db, 0.6)


func play_music(id: String, fade: float = 0.8) -> void:
	if id.is_empty():
		stop_music(fade)
		return
	if id == current_music:
		return
	var stream := _stream(MUSIC_PATH % id, true)
	if stream == null:
		return
	current_music = id
	var old := _music_players[_active_music]
	_active_music = 1 - _active_music
	var new := _music_players[_active_music]
	new.stream = stream
	new.volume_db = -40.0 if fade > 0.0 else _music_db
	new.play()
	if _music_tween != null and _music_tween.is_valid():
		_music_tween.kill()
	_music_tween = create_tween().set_parallel()
	_music_tween.tween_property(new, "volume_db", _music_db, maxf(fade, 0.01))
	if old.playing:
		_music_tween.tween_property(old, "volume_db", -40.0, maxf(fade, 0.01))
		_music_tween.chain().tween_callback(old.stop)


func stop_music(fade: float = 0.8) -> void:
	current_music = ""
	var player := _music_players[_active_music]
	if not player.playing:
		return
	if _music_tween != null and _music_tween.is_valid():
		_music_tween.kill()
	_music_tween = create_tween()
	_music_tween.tween_property(player, "volume_db", -40.0, maxf(fade, 0.01))
	_music_tween.tween_callback(player.stop)


func play_ambience(id: String) -> void:
	if id != current_ambience:
		current_ambience = id
		_play_loop(_ambience, id, -8.0)


## La pluie s'entend par-dessus l'ambiance du quartier.
func play_rain(on: bool) -> void:
	if on != _rain.playing:
		_play_loop(_rain, "rain_loop" if on else "", -12.0)


func _play_loop(player: AudioStreamPlayer, id: String, volume_db: float) -> void:
	player.stop()
	player.stream = null if id.is_empty() else _stream(SFX_PATH % id, true)
	player.volume_db = volume_db
	if player.stream != null:
		player.play()


func _stream(path: String, looping: bool) -> AudioStream:
	if _cache.has(path):
		return _cache[path]
	if not ResourceLoader.exists(path):
		if not _missing.has(path):
			_missing[path] = true
			push_warning("Son introuvable : %s" % path)
		return null
	var stream: AudioStream = load(path)
	if looping and stream is AudioStreamWAV:
		var wav := stream as AudioStreamWAV
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		wav.loop_end = int(round(wav.get_length() * wav.mix_rate))
	elif looping and stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = true
	_cache[path] = stream
	return stream


func _player(bus: String) -> AudioStreamPlayer:
	var player := AudioStreamPlayer.new()
	player.bus = bus
	add_child(player)
	return player


func _apply_volumes() -> void:
	_set_bus_volume("Music", float(Settings.get_value("music_volume")))
	_set_bus_volume("SFX", float(Settings.get_value("sfx_volume")))


static func _set_bus_volume(bus: String, linear: float) -> void:
	var index := AudioServer.get_bus_index(bus)
	if index < 0:
		return
	AudioServer.set_bus_mute(index, linear <= 0.001)
	AudioServer.set_bus_volume_db(index, linear_to_db(clampf(linear, 0.001, 1.0)))


static func _ensure_bus(bus: String) -> void:
	if AudioServer.get_bus_index(bus) >= 0:
		return
	AudioServer.add_bus()
	var index := AudioServer.bus_count - 1
	AudioServer.set_bus_name(index, bus)
	AudioServer.set_bus_send(index, "Master")
