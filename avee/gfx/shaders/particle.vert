#version 330 core
layout(location = 0) in vec2 a_corner;  // -0.5..0.5
layout(location = 1) in vec2 i_pos;
layout(location = 2) in float i_size;
layout(location = 3) in vec4 i_color;

uniform mat4 u_projection;
out vec2 v_uv;
out vec4 v_color;

void main() {
    v_uv = a_corner * 2.0;
    v_color = i_color;
    vec2 pixel = i_pos + a_corner * i_size;
    gl_Position = u_projection * vec4(pixel, 0.0, 1.0);
}
