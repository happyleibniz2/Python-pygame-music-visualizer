#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform sampler2D u_bloom0;
uniform sampler2D u_bloom1;
uniform sampler2D u_bloom2;
uniform float u_intensity;
uniform vec3 u_weights;
out vec4 frag_color;
void main() {
    vec3 base = texture(u_texture, v_uv).rgb;
    vec3 bloom = texture(u_bloom0, v_uv).rgb * u_weights.x
        + texture(u_bloom1, v_uv).rgb * u_weights.y
        + texture(u_bloom2, v_uv).rgb * u_weights.z;
    frag_color = vec4(base + bloom * u_intensity, 1.0);
}
