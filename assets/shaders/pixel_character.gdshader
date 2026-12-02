shader_type canvas_item;

uniform vec2 frame_grid = vec2(8.0, 4.0);
uniform vec4 outline_color : source_color = vec4(0.055, 0.09, 0.14, 1.0);
uniform vec4 rim_color : source_color = vec4(0.96, 0.76, 0.38, 0.18);
uniform float outline_width : hint_range(0.0, 2.0) = 1.0;

void fragment() {
	vec4 base = texture(TEXTURE, UV);
	vec4 modulation = COLOR;
	vec2 frame = floor(UV * frame_grid);
	vec2 local_uv = fract(UV * frame_grid);
	vec2 pixel_step = TEXTURE_PIXEL_SIZE * outline_width;
	float neighbors = 0.0;
	float transparent_neighbors = 0.0;

	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			if (x == 0 && y == 0) {
				continue;
			}
			vec2 local_sample = local_uv + vec2(float(x), float(y)) * pixel_step * frame_grid;
			if (any(lessThan(local_sample, vec2(0.0))) || any(greaterThanEqual(local_sample, vec2(1.0)))) {
				continue;
			}
			vec2 sample_uv = UV + vec2(float(x), float(y)) * pixel_step;
			float alpha = texture(TEXTURE, sample_uv).a;
			neighbors = max(neighbors, alpha);
			transparent_neighbors = max(transparent_neighbors, 1.0 - alpha);
		}
	}

	if (base.a > 0.01) {
		COLOR = base * modulation;
		COLOR.rgb = mix(COLOR.rgb, rim_color.rgb, transparent_neighbors * rim_color.a);
	} else {
		COLOR = outline_color;
		COLOR.a *= neighbors * modulation.a;
	}
}
