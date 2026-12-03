#version 330 core
layout(location = 0) in vec2 a_pos;  // -1..1
uniform mat4 u_projection;
uniform vec4 u_rect;                 // center, half extents
out vec2 v_local;
out vec2 v_half;
void main() {
    v_local = a_pos * u_rect.zw;
    v_half = u_rect.zw;
    gl_Position = u_projection * vec4(u_rect.xy + v_local, 0.0, 1.0);
}
