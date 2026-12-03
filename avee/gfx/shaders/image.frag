#version 330 core
in vec2 v_uv;
in vec2 v_local;

uniform sampler2D u_texture;
uniform vec4 u_tint;
uniform float u_shape;          // 0 = rounded rect, 1 = circle, 2 = polygon
uniform float u_corner;         // rounded rect radius in normalized units
uniform float u_sides;
uniform float u_border;         // border thickness in normalized units
uniform vec4 u_border_color;
uniform float u_opacity;

out vec4 frag_color;

float rounded_box(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main() {
    float distance;
    if (u_shape > 1.5) {
        float angle = atan(v_local.y, v_local.x) + 3.14159265;
        float sector = 6.2831853 / max(3.0, u_sides);
        float a = mod(angle, sector) - sector * 0.5;
        distance = length(v_local) * cos(a) - cos(sector * 0.5);
    } else if (u_shape > 0.5) {
        distance = length(v_local) - 1.0;
    } else {
        distance = rounded_box(v_local, vec2(1.0), clamp(u_corner, 0.0, 1.0));
    }
    float aa = max(fwidth(distance), 0.002);
    float alpha = 1.0 - smoothstep(-aa, aa, distance);
    if (alpha < 0.002) discard;

    vec4 texel = texture(u_texture, v_uv) * u_tint;
    float border_start = -max(u_border, 0.0);
    float border_mix = u_border > 0.0001 ? smoothstep(border_start - aa, border_start + aa, distance) : 0.0;
    vec4 color = mix(texel, u_border_color, border_mix);
    color.a *= alpha * u_opacity;
    frag_color = color;
}
