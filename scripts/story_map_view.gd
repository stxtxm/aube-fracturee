extends Node2D

const MapView := preload("res://scripts/map_view.gd")
const TILE_SIZE := 32
const VEILWARDEN_TEX := preload("res://assets/enemies/enemy_golem.png")

enum Region { DUNGEON, RUINED_INN }

const DUNGEON_START_CELL := Vector2i(2, 3)
const RELIC_CELL := Vector2i(12, 7)
const BOSS_GATE_CELL := Vector2i(17, 6)
const BOSS_CELL := Vector2i(21, 6)
const INN_START_CELL := Vector2i(5, 4)
const INNKEEPER_CELL := Vector2i(12, 9)

const DUNGEON_ROWS := [
    "#########################",
    "#.....##........#########",
    "#.....##........#########",
    "#.D.......#.....##......#",
    "#.....##..#.#...##..#...#",
    "#.....##........##......#",
    "########.........G...B..#",
    "########....R...##......#",
    "########.....#..##..#...#",
    "########.....#..##......#",
    "########........#########",
    "########........#########",
    "#########################",
]

const RUINED_INN_ROWS := [
    "#########################",
    "#.......................#",
    "#.#######.x.....#####...#",
    "#.#iiiii#..x....#xxx#...#",
    "#.#iiBii#....x..#xxx#...#",
    "#.#iiiii#.......#xxx#...#",
    "#.#iiiii#.......#####...#",
    "#.###D###...............#",
    "#.....................x.#",
    "#..###......N.....x.....#",
    "#..#x#..x...............#",
    "#..#x#.....####.........#",
    "#..........#xx#......x..#",
    "#......x...####.........#",
    "#........x.......x......#",
    "#.......................#",
    "#########################",
]

var region := Region.DUNGEON
var tiles: Array = []
var map_width := 0
var map_height := 0
var _gate_open := false
var _time := 0.0


func setup(next_region: int) -> void:
    region = next_region
    _gate_open = false
    var rows: Array = DUNGEON_ROWS if region == Region.DUNGEON else RUINED_INN_ROWS
    map_height = rows.size()
    map_width = str(rows[0]).length()
    tiles.clear()
    for y in map_height:
        var row_text := str(rows[y])
        if row_text.length() != map_width:
            push_error("Carte scénarisée : ligne %d de longueur incorrecte" % y)
            return
        var row := PackedByteArray()
        row.resize(map_width)
        for x in map_width:
            row[x] = _tile_for(row_text.substr(x, 1))
        tiles.append(row)
    queue_redraw()


func tile_at(cell: Vector2i) -> int:
    if cell.x < 0 or cell.y < 0 or cell.x >= map_width or cell.y >= map_height:
        return MapView.Tile.WALL
    var row: PackedByteArray = tiles[cell.y]
    return int(row[cell.x])


func open_boss_gate() -> void:
    if region != Region.DUNGEON or _gate_open:
        return
    _gate_open = true
    var row: PackedByteArray = tiles[BOSS_GATE_CELL.y]
    row[BOSS_GATE_CELL.x] = MapView.Tile.PATH
    queue_redraw()


func _tile_for(symbol: String) -> int:
    if symbol == "#" or symbol == "x" or symbol == "G":
        return MapView.Tile.WALL
    return MapView.Tile.PATH


func _process(delta: float) -> void:
    if region == Region.DUNGEON:
        _time += delta
        queue_redraw()


func _draw() -> void:
    var rows: Array = DUNGEON_ROWS if region == Region.DUNGEON else RUINED_INN_ROWS
    for y in map_height:
        var row_text := str(rows[y])
        for x in map_width:
            var symbol := row_text.substr(x, 1)
            var rect := Rect2(Vector2(x, y) * TILE_SIZE, Vector2.ONE * TILE_SIZE)
            if region == Region.DUNGEON:
                _draw_dungeon_tile(rect, symbol, x, y)
            else:
                _draw_ruins_tile(rect, symbol, x, y)
            match symbol:
                "D":
                    _draw_arch(rect)
                "R":
                    _draw_relic(rect)
                "G":
                    _draw_gate(rect)
                "B":
                    _draw_warden(rect)
                "N":
                    _draw_innkeeper(rect)
                "i":
                    _draw_floorboards(rect)
                "x":
                    _draw_rubble(rect, x, y)
                _:
                    pass
    if region == Region.DUNGEON:
        _draw_torch(Vector2i(3, 1))
        _draw_torch(Vector2i(13, 2))
        _draw_torch(Vector2i(9, 10))
        _draw_torch(Vector2i(22, 4))


func _draw_dungeon_tile(rect: Rect2, symbol: String, x: int, y: int) -> void:
    if symbol == "#" or (symbol == "G" and not _gate_open):
        draw_rect(rect, Color("#292d3b"))
        draw_rect(Rect2(rect.position + Vector2(2, 2), rect.size - Vector2(4, 4)), Color("#41414d"))
        var seam_y := rect.position.y + (15.0 if (x + y) % 2 == 0 else 8.0)
        draw_line(Vector2(rect.position.x + 3, seam_y), Vector2(rect.end.x - 3, seam_y), Color("#55515a"), 1.0)
        if (x + y) % 2 == 0:
            draw_line(Vector2(rect.position.x + 16, rect.position.y + 3), Vector2(rect.position.x + 16, seam_y), Color("#55515a"), 1.0)
    else:
        draw_rect(rect, Color("#343544") if (x + y) % 2 == 0 else Color("#393948"))
        draw_rect(rect, Color("#56515a", 0.24), false, 1.0)


func _draw_ruins_tile(rect: Rect2, symbol: String, x: int, y: int) -> void:
    if symbol == "#":
        draw_rect(rect, Color("#242631"))
        draw_rect(Rect2(rect.position + Vector2(2, 2), rect.size - Vector2(4, 4)), Color("#393943"))
        draw_line(Vector2(rect.position.x + 4, rect.position.y + 15), Vector2(rect.end.x - 4, rect.position.y + 15), Color("#55515a"), 1.0)
    elif symbol == "x":
        draw_rect(rect, Color("#49444a"))
    elif symbol == "i" or symbol == "B":
        draw_rect(rect, Color("#58463d") if (x + y) % 2 == 0 else Color("#665144"))
        draw_line(Vector2(rect.position.x + 3, rect.end.y - 5), Vector2(rect.end.x - 3, rect.end.y - 5), Color("#3d3434"), 1.0)
    else:
        draw_rect(rect, Color("#393842") if (x + y) % 2 == 0 else Color("#413e43"))
        draw_rect(rect, Color("#68605b", 0.3), false, 1.0)


func _draw_arch(rect: Rect2) -> void:
    var center := rect.get_center()
    draw_rect(Rect2(center + Vector2(-13, -7), Vector2(5, 23)), Color("#786253"))
    draw_rect(Rect2(center + Vector2(8, -7), Vector2(5, 23)), Color("#786253"))
    draw_arc(center + Vector2(0, -6), 13.0, PI, TAU, 16, Color("#a79176"), 4.0, true)
    draw_rect(Rect2(center + Vector2(-8, 8), Vector2(16, 3)), Color("#b5a080"))


func _draw_relic(rect: Rect2) -> void:
    var center := rect.get_center()
    var pulse := 0.75 + 0.25 * sin(_time * 3.2)
    draw_circle(center, 16.0, Color(0.38, 0.75, 0.89, 0.12 * pulse))
    draw_colored_polygon(PackedVector2Array([
        center + Vector2(0, -13), center + Vector2(7, -2),
        center + Vector2(4, 11), center + Vector2(-4, 11),
        center + Vector2(-7, -2),
    ]), Color("#78d8dc"))
    draw_colored_polygon(PackedVector2Array([
        center + Vector2(0, -8), center + Vector2(3, -1), center + Vector2(0, 5),
        center + Vector2(-3, -1),
    ]), Color("#d9fff0"))


func _draw_gate(rect: Rect2) -> void:
    var center := rect.get_center()
    if _gate_open:
        draw_circle(center, 13.0, Color(0.67, 0.40, 0.89, 0.13))
        draw_line(center + Vector2(-10, -11), center + Vector2(8, 9), Color("#b98ad3"), 2.0)
        draw_line(center + Vector2(-8, 10), center + Vector2(11, -8), Color("#b98ad3"), 2.0)
        return
    draw_rect(Rect2(center + Vector2(-12, -14), Vector2(24, 28)), Color("#28232e"))
    draw_arc(center + Vector2(0, -5), 12.0, PI, TAU, 14, Color("#a56bb9"), 3.0, true)
    for x_offset in [-8.0, 0.0, 8.0]:
        draw_line(center + Vector2(x_offset, -5), center + Vector2(x_offset, 13), Color("#bd8bc9"), 2.0)
    draw_line(center + Vector2(-11, 3), center + Vector2(11, 3), Color("#bd8bc9"), 2.0)


func _draw_warden(rect: Rect2) -> void:
    var frame := int(_time * 2.5) % 4
    var source := Rect2(Vector2(frame * 72, 0), Vector2(72, 72))
    var target := Rect2(rect.get_center() + Vector2(-26, -40), Vector2(52, 52))
    var pulse := 0.6 + 0.4 * sin(_time * 2.0)
    draw_circle(rect.get_center(), 25.0, Color(0.55, 0.23, 0.72, 0.13 * pulse))
    draw_texture_rect_region(VEILWARDEN_TEX, target, source)


func _draw_torch(cell: Vector2i) -> void:
    var center := (Vector2(cell) + Vector2(0.5, 0.5)) * TILE_SIZE
    var pulse := 0.82 + 0.18 * sin(_time * 6.0 + float(cell.x))
    draw_circle(center, 13.0 + pulse * 2.0, Color(1.0, 0.51, 0.19, 0.12))
    draw_rect(Rect2(center + Vector2(-2, -4), Vector2(4, 6)), Color("#ffb650"))
    draw_rect(Rect2(center + Vector2(-1, -3), Vector2(2, 3)), Color("#fff1a1"))


func _draw_rubble(rect: Rect2, x: int, y: int) -> void:
    var center := rect.get_center()
    draw_colored_polygon(PackedVector2Array([
        center + Vector2(-12, 8), center + Vector2(-7, -3), center + Vector2(1, -7),
        center + Vector2(10, -1), center + Vector2(12, 8),
    ]), Color("#69605c") if (x + y) % 2 == 0 else Color("#58545a"))
    draw_line(center + Vector2(-6, 2), center + Vector2(5, -2), Color("#82766d"), 1.0)


func _draw_floorboards(rect: Rect2) -> void:
    var center := rect.get_center()
    draw_rect(Rect2(center + Vector2(-5, -7), Vector2(10, 4)), Color("#3c3031"))
    draw_rect(Rect2(center + Vector2(-4, -10), Vector2(8, 5)), Color("#795b4b"))
    draw_rect(Rect2(center + Vector2(-6, 8), Vector2(12, 7)), Color("#3f3434"))
    draw_rect(Rect2(center + Vector2(-4, 6), Vector2(8, 5)), Color("#8b644b"))


func _draw_innkeeper(rect: Rect2) -> void:
    var center := rect.get_center()
    _draw_shadow_ellipse(center + Vector2(0, 9), Vector2(7, 3), Color("#211f26"))
    draw_rect(Rect2(center + Vector2(-5, -5), Vector2(10, 13)), Color("#6a8191"))
    draw_rect(Rect2(center + Vector2(-4, -12), Vector2(8, 8)), Color("#d2a27b"))
    draw_rect(Rect2(center + Vector2(-6, -14), Vector2(12, 4)), Color("#454249"))
    draw_rect(Rect2(center + Vector2(-4, -2), Vector2(2, 2)), Color("#2b2630"))


func _draw_shadow_ellipse(center: Vector2, radii: Vector2, color: Color) -> void:
    var points := PackedVector2Array()
    for i in 12:
        var angle := TAU * float(i) / 12.0
        points.append(center + Vector2(cos(angle) * radii.x, sin(angle) * radii.y))
    draw_colored_polygon(points, color)
