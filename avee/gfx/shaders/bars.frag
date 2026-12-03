#version 330 core
in vec4 v_color;
in vec2 v_coord;
in vec2 v_half;
in float v_along;

uniform float u_shape;      // 0 = rect/sharp, 1 = rounded
uniform float u_roundness;

out vec4 frag_color;

float rounded_box(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main() {
    vec4 color = v_color;
    color.rgb *= mix(0.82, 1.18, clamp(v_along, 0.0, 1.0));
    if (u_shape > 0.5) {
        float radius = min(v_half.x, v_half.y) * clamp(u_roundness, 0.0, 1.0);
        float distance = rounded_box(v_coord, v_half, radius);
        float aa = max(fwidth(distance), 0.75);
        color.a *= 1.0 - smoothstep(-aa, aa, distance);
    }
    if (color.a < 0.003) discard;
    frag_color = color;
}
