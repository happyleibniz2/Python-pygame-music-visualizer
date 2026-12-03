#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform float u_axis; // 0 = mirror left/right, 1 = mirror top/bottom
uniform float u_mix;
out vec4 frag_color;
void main() {
    vec4 original = texture(u_texture, v_uv);
    vec2 mirrored_uv = v_uv;
    if (u_axis < 0.5) {
        mirrored_uv.x = 1.0 - mirrored_uv.x;
    } else {
        mirrored_uv.y = 1.0 - mirrored_uv.y;
    }
    vec4 mirrored = texture(u_texture, mirrored_uv);
    frag_color = mix(original, mirrored, clamp(u_mix, 0.0, 1.0));
}
