#version 330 core
in vec2 v_local;
in vec2 v_half;
uniform vec4 u_color;
uniform float u_radius;
uniform vec4 u_border_color;
uniform float u_border_width;
out vec4 frag_color;

float rounded_box(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main() {
    float radius = min(u_radius, min(v_half.x, v_half.y));
    float distance = rounded_box(v_local, v_half, radius);
    float aa = max(fwidth(distance), 0.6);
    float alpha = 1.0 - smoothstep(-aa, aa, distance);
    if (alpha < 0.002) discard;
    vec4 color = u_color;
    if (u_border_width > 0.0) {
        float border = smoothstep(-u_border_width - aa, -u_border_width + aa, distance);
        color = mix(u_color, u_border_color, border);
    }
    frag_color = vec4(color.rgb, color.a * alpha);
}
