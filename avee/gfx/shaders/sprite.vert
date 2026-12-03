#version 330 core
layout(location = 0) in vec2 a_pos;
layout(location = 1) in vec2 a_uv;
uniform mat4 u_projection;
uniform vec4 u_rect; // center x/y, half width/height in pixels
out vec2 v_uv;
void main() {
    v_uv = a_uv;
    vec2 pixel = u_rect.xy + a_pos * u_rect.zw;
    gl_Position = u_projection * vec4(pixel, 0.0, 1.0);
}
