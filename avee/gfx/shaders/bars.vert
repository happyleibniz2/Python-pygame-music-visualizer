#version 330 core
layout(location = 0) in vec2 a_corner;   // x: -0.5..0.5, y: 0..1
layout(location = 1) in vec2 i_pos;
layout(location = 2) in vec2 i_tangent;
layout(location = 3) in vec2 i_normal;
layout(location = 4) in vec2 i_size;     // width, height in pixels
layout(location = 5) in vec4 i_color;

uniform mat4 u_projection;
uniform float u_mirror;
uniform float u_taper;

out vec4 v_color;
out vec2 v_coord;      // local pixel coordinates for SDF
out vec2 v_half;       // SDF half extents
out float v_along;

void main() {
    float side = a_corner.y;
    if (u_mirror > 0.5) {
        side = a_corner.y * 2.0 - 1.0;
    }
    float taper_t = u_mirror > 0.5 ? abs(side) : side;
    float width_scale = mix(1.0, u_taper, taper_t);
    vec2 pixel = i_pos
        + i_tangent * (a_corner.x * i_size.x * width_scale)
        + i_normal * (side * i_size.y);

    float center_y = u_mirror > 0.5 ? 0.0 : i_size.y * 0.5;
    v_coord = vec2(a_corner.x * i_size.x, side * i_size.y - center_y);
    v_half = vec2(i_size.x * 0.5, u_mirror > 0.5 ? i_size.y : i_size.y * 0.5);
    v_along = abs(side);
    v_color = i_color;
    gl_Position = u_projection * vec4(pixel, 0.0, 1.0);
}
