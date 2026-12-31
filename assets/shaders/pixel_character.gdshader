shader_type canvas_item;
// Liseré froid sur le bord des silhouettes : il les détache des décors nocturnes.

uniform vec2 frame_grid = vec2(8.0, 4.0);
uniform vec4 rim_color : source_color = vec4(0.45, 0.85, 1.0, 0.16);

void fragment() {
	// COLOR contient déjà la texture et la teinte : ne pas les multiplier à nouveau.
	vec2 local_uv = fract(UV * frame_grid);
	float edge = 0.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 offset = vec2(float(x), float(y)) * TEXTURE_PIXEL_SIZE;
			vec2 neighbor = local_uv + offset * frame_grid;
			// L'image voisine de la planche ne compte pas.
			if (all(greaterThanEqual(neighbor, vec2(0.0))) && all(lessThan(neighbor, vec2(1.0)))) {
				edge = max(edge, 1.0 - texture(TEXTURE, UV + offset).a);
			}
		}
	}
	COLOR.rgb = mix(COLOR.rgb, rim_color.rgb, edge * rim_color.a);
}
