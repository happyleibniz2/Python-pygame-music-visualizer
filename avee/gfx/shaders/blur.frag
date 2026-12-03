#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform sampler2D u_original;
uniform vec2 u_direction;
uniform float u_final;
uniform float u_mix;
uniform vec4 u_tint;
out vec4 frag_color;

void main() {
    vec4 sum = vec4(0.0);
    sum += texture(u_texture, v_uv - 4.0 * u_direction) * 0.063327;
    sum += texture(u_texture, v_uv - 3.0 * u_direction) * 0.093095;
    sum += texture(u_texture, v_uv - 2.0 * u_direction) * 0.122589;
    sum += texture(u_texture, v_uv - 1.0 * u_direction) * 0.144599;
    sum += texture(u_texture, v_uv) * 0.152781;
    sum += texture(u_texture, v_uv + 1.0 * u_direction) * 0.144599;
    sum += texture(u_texture, v_uv + 2.0 * u_direction) * 0.122589;
    sum += texture(u_texture, v_uv + 3.0 * u_direction) * 0.093095;
    sum += texture(u_texture, v_uv + 4.0 * u_direction) * 0.063327;
    if (u_final > 0.5) {
        vec4 original = texture(u_original, v_uv);
        frag_color = mix(original, sum * u_tint, clamp(u_mix, 0.0, 1.0));
    } else {
        frag_color = sum;
    }
}
