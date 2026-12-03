#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform float u_threshold;
uniform float u_knee;
out vec4 frag_color;
void main() {
    vec3 color = texture(u_texture, v_uv).rgb;
    float brightness = max(color.r, max(color.g, color.b));
    float soft = brightness - u_threshold + u_knee;
    soft = clamp(soft, 0.0, 2.0 * u_knee);
    soft = soft * soft / (4.0 * u_knee + 0.0001);
    float contribution = max(soft, brightness - u_threshold) / max(brightness, 0.0001);
    frag_color = vec4(color * contribution, 1.0);
}
