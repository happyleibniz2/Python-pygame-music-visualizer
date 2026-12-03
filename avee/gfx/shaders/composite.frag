#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform float u_fade;
out vec4 frag_color;
void main() {
    vec4 color = texture(u_texture, v_uv);
    frag_color = vec4(color.rgb * u_fade, 1.0);
}
