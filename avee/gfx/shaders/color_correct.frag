#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform float u_saturation;
uniform float u_contrast;
uniform float u_brightness;
uniform float u_gamma;
uniform vec4 u_tint;
uniform float u_vignette;
uniform vec2 u_resolution;
out vec4 frag_color;
void main() {
    vec4 texel = texture(u_texture, v_uv);
    vec3 color = texel.rgb * u_brightness;
    float luma = dot(color, vec3(0.2126, 0.7152, 0.0722));
    color = mix(vec3(luma), color, u_saturation);
    color = (color - 0.5) * u_contrast + 0.5;
    color *= u_tint.rgb;
    color = pow(max(color, vec3(0.0)), vec3(1.0 / max(u_gamma, 0.05)));
    vec2 p = v_uv - 0.5;
    p.x *= u_resolution.x / max(u_resolution.y, 1.0);
    float vignette = smoothstep(0.95, 0.25, length(p));
    color *= mix(1.0, vignette, u_vignette);
    frag_color = vec4(color, texel.a);
}
