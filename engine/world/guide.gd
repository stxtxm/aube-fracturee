extends Node2D
## Le guide (game.json › guide) : la petite lumière qui vole devant le héros, sur le
## chemin de l'objectif, et l'attend au-dessus de lui une fois arrivée.

const Prop = preload("res://engine/world/prop.gd")
const Actor = preload("res://engine/world/actor.gd")
## Avance sur le héros, en cases.
const LEAD := 3
## Hauteur de vol, en pixels de décor.
const HEIGHT := 30.0
## Halos superposés : diamètre et force.
const LAYERS := [[170.0, 0.32], [46.0, 0.75], [15.0, 1.0]]

var world: Node
var goal: Variant = null
var _time := 0.0


func _init(owner_world: Node, color: Color) -> void:
	world = owner_world
	z_index = 5
	var additive := CanvasItemMaterial.new()
	additive.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	material = additive
	for layer: Array in LAYERS:
		var sprite := Sprite2D.new()
		sprite.texture = Prop.disc()
		sprite.scale = Vector2.ONE * float(layer[0]) / sprite.texture.get_width()
		sprite.modulate = Color(color.lerp(Color.WHITE, 0.8 if layer == LAYERS[-1] else 0.0), float(layer[1]))
		sprite.use_parent_material = true
		add_child(sprite)
	var trail := CPUParticles2D.new()
	trail.texture = Prop.disc()
	trail.amount = 16
	trail.lifetime = 1.1
	trail.local_coords = false
	trail.gravity = Vector2(0, 14)
	trail.spread = 180.0
	trail.initial_velocity_max = 7.0
	trail.scale_amount_min = 0.03
	trail.scale_amount_max = 0.09
	trail.color = Color(color, 0.8)
	trail.use_parent_material = true
	add_child(trail)


func _process(delta: float) -> void:
	_time += delta
	var spot := _spot() + Vector2(cos(_time * 1.7) * 5.0, sin(_time * 2.6) * 4.0)
	# Loin derrière (changement d'objectif, téléportation d'un script), elle rattrape d'un coup.
	global_position = spot if global_position.distance_to(spot) > 600.0 else global_position.lerp(spot, 1.0 - exp(-delta * 3.5))


func _spot() -> Vector2:
	var hero: Vector2 = world.player.global_position
	if goal == null:
		return hero + Vector2(-18, -HEIGHT - 14)
	var route: Array = world.route_to(goal)
	if route.size() < 2:
		return hero + Vector2(-18, -HEIGHT - 14)
	return (Actor.cell_center(route[LEAD]) if route.size() > LEAD + 1 else world.above(goal)) + Vector2(0, -HEIGHT)
