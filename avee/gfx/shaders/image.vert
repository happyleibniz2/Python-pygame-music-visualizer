#version 330 core
layout(location = 0) in vec2 a_pos;   // -1..1
layout(location = 1) in vec2 a_uv;    // 0..1

uniform mat4 u_projection;
uniform vec2 u_center;
uniform float u_radius;
uniform float u_rotation;

out vec2 v_uv;
out vec2 v_local;

void main() {
    v_uv = a_uv;
    v_local = a_pos;
    float c = cos(u_rotation);
    float s = sin(u_rotation);
    vec2 rotated = vec2(a_pos.x * c - a_pos.y * s, a_pos.x * s + a_pos.y * c);
    vec2 pixel = u_center + rotated * u_radius;
    gl_Position = u_projection * vec4(pixel, 0.0, 1.0);
}
