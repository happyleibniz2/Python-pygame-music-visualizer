#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform sampler2D u_history;
uniform float u_decay;
uniform vec2 u_offset;
uniform float u_zoom;
out vec4 frag_color;
void main() {
    vec4 current = texture(u_texture, v_uv);
    vec2 history_uv = (v_uv - 0.5) * u_zoom + 0.5 + u_offset;
    vec4 previous = texture(u_history, history_uv) * u_decay;
    frag_color = max(current, previous);
}
