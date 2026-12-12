extends Node2D

## S2 (carpisma) yoneticisi — Godot DOD (native C++).
## Ayri sahne: res://scenes/S2Main.tscn (export edilmis build --scene kabul etmez; runner
## ana sahneyi exe yanina gecici override.cfg yazarak S2Main.tscn yapar).
## S1 sahnesine ve BenchmarkOrchestrator'a dokunmaz.
##
## Her kare (tek C++ cagrisi zinciri, bu sirayla):
##   1. Hareket: MovementWorld.update (S1 ile ayni kod)
##   2-5. MovementWorld.collide: uniform grid (counting sort), komsu hucre
##        testi (j > i), elastik tepki, kesisen cift sayisi
## Veri SoA dizilerinde, grid entity INDEKSI tutar.
##
## Simulasyon her modda sabit dt = 1/60 ile ilerler (dort yapilandirma kare
## kare ayni durumu isler).
##
## Modlar:
##   --validate : --frames kare; kare basina cift sayilari dosyaya yazilir
##                (N <= 2000'de O(N^2) kontrol sutunu ile).
##   aksi halde : olcum. Pencere KARE sayisiyla tanimli (S2Params): kare 1..W
##                warmup (bellek/goruntu W'de okunur), kare W+1..W+M olculur.
##                Ornek = o karenin GERCEK suresi: ardisik _process cagrilari
##                arasi Time.get_ticks_usec farki (delta degil: Godot delta'yi
##                8/60 s ile sinirlar). CSV'ye collision_pairs_mean eklenir.

@export var entity_counts: Array[int] = [1000, 5000, 10000, 50000, 100000]

var _world: RefCounted = null         # MovementWorld (native)
var _multimesh: MultiMesh
var _session: S1RunSession
var _stats: FrameStatistics

var _is_testing := false
var _warmup := 0
var _measure := 0
var _step_index := 0      # bu testte islenen simulasyon adimi sayisi
var _prev_step := 0       # onceki karede islenen adim (0: yok)
var _last_usec := 0
var _measured_usec := 0
var _pairs_sum := 0.0
var _pairs_frames := 0

# Dogrulama
var _validating := false
var _frame := 0
var _lines := PackedStringArray()
var _bruteforce := false


func _ready() -> void:
	_session = S1RunSession.new("dod", "[S2 DOD]", get_tree())
	_session.apply_display(get_window())
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0

	_stats = FrameStatistics.new()

	_multimesh = MultiMesh.new()
	_multimesh.transform_format = MultiMesh.TRANSFORM_2D
	_multimesh.use_colors = true
	var quad := QuadMesh.new()
	quad.size = Vector2(2.0 * S2Params.RADIUS, 2.0 * S2Params.RADIUS)
	_multimesh.mesh = quad
	var mm := MultiMeshInstance2D.new()
	mm.multimesh = _multimesh
	add_child(mm)

	if ClassDB.class_exists("MovementWorld"):
		_world = ClassDB.instantiate("MovementWorld")

	if not _session.setup(entity_counts):
		return
	var args := _session.args
	if args.scenario != "S2" or not args.unattended or not args.is_parity():
		_session.fail(S1RunSession.EXIT_BAD_ARGS,
			"S2 sahnesi yalnizca --scenario=S2, --profile=parity ve --n ile calisir.")
		return
	if _world == null or not _world.has_method("collide"):
		_session.fail(S1RunSession.EXIT_SETUP_FAILED,
			"MovementWorld (S2 metotlariyla) yuklenemedi; template_release DLL'i guncel kaynaktan derlenmeli.")
		return

	if args.validate:
		_validating = true
		_bruteforce = args.n <= S2Params.VALIDATE_BRUTEFORCE_MAX_N
		_spawn()
		print("[S2 DOD] Dogrulama: N=%d, seed=%d, %d kare, dt=1/60%s" % [
			args.n, args.run_seed(), args.frames, ", O(N^2) kontrol" if _bruteforce else ""])


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and _session != null:
		_session.on_focus_out(_is_testing)


func _spawn() -> void:
	var n := _session.args.n
	_world.spawn_s2(n, S2Params.SPEED, S2Params.WORLD_MIN, S2Params.WORLD_MAX, _session.args.run_seed())
	_multimesh.instance_count = n


## Bir kare: hareket + carpisma. Kesisen cift sayisini dondurur.
func _step(dt: float) -> int:
	_world.update(dt, S2Params.WORLD_MIN, S2Params.WORLD_MAX)
	# --no-collide kontrol kosusu (yalnizca olcum modunda): carpisma adimi atlanir
	var pairs := 0
	if not _session.args.no_collide:
		pairs = _world.collide(S2Params.WORLD_MIN, S2Params.WORLD_MAX, S2Params.CELL)
	_multimesh.buffer = _world.get_buffer()
	return pairs


func _process(delta: float) -> void:
	if _validating:
		_validate_frame()
		return

	if _session.waiting_to_start():
		if not _session.tick_idle(delta):
			return
		_start_test()

	if not _is_testing:
		return

	# Gercek saat: onceki karenin (adim _prev_step) suresi = ardisik
	# _process cagrilari arasi
	var now := Time.get_ticks_usec()
	if _prev_step > _warmup:
		var us := now - _last_usec
		_stats.add_sample(us / 1000.0)
		_measured_usec += us
		if _prev_step >= _warmup + _measure:
			_is_testing = false
			var mean := _pairs_sum / _pairs_frames if _pairs_frames > 0 else 0.0
			_session.finish(_stats, _measured_usec / 1000000.0, "na", "na", mean)
			return
	_last_usec = now

	# Simulasyon adimi (sabit dt)
	_step_index += 1
	var pairs := _step(S2Params.FIXED_DT)
	# Warmup sonu: bellek ve goruntu anlik kaydi (S1RunSession'in warmup-sonu yuvasi)
	if _step_index == _warmup:
		_session.after_timer_advance(3.0, 0.0, get_window())
	if _step_index > _warmup and _step_index <= _warmup + _measure:
		_pairs_sum += pairs
		_pairs_frames += 1
	_prev_step = _step_index


func _start_test() -> void:
	_is_testing = true
	_warmup = S2Params.warmup_frames(_session.args.n)
	_measure = S2Params.measure_frames(_session.args.n)
	_step_index = 0
	_prev_step = 0
	_measured_usec = 0
	_stats.reset()
	_pairs_sum = 0.0
	_pairs_frames = 0
	_session.on_test_started(get_window())
	_spawn()
	print("[S2 DOD] Test basladi: %d entity, seed=%d,%s warmup kare 1-%d, olcum kare %d-%d" % [
		_session.args.n, _session.args.run_seed(), " CARPISMA KAPALI (kontrol)," if _session.args.no_collide else "", _warmup, _warmup + 1, _warmup + _measure])


func _validate_frame() -> void:
	_frame += 1
	_world.update(S2Params.FIXED_DT, S2Params.WORLD_MIN, S2Params.WORLD_MAX)
	# O(N^2) sayim, tepkiden ONCE ayni pozisyonlarda (referansla ayni)
	var bf: int = _world.count_pairs_bruteforce(S2Params.CELL) if _bruteforce else 0
	var pairs: int = _world.collide(S2Params.WORLD_MIN, S2Params.WORLD_MAX, S2Params.CELL)
	var responses: int = _world.get_last_responses()
	_multimesh.buffer = _world.get_buffer()
	if _bruteforce:
		_lines.append("%d,%d,%d,%d" % [_frame, pairs, responses, bf])
	else:
		_lines.append("%d,%d,%d" % [_frame, pairs, responses])

	if _frame >= _session.args.frames:
		_validating = false
		var ok := S2Validation.write(_session.args.out_path, _lines, _bruteforce)
		print("[S2 DOD] Dogrulama bitti: %d kare -> %s" % [_frame, _session.args.out_path])
		get_tree().quit(0 if ok else S1RunSession.EXIT_WRITE_FAILED)
