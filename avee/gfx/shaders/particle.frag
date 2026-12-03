#version 330 core
in vec2 v_uv;
in vec4 v_color;
out vec4 frag_color;
void main() {
    float distance = length(v_uv);
    float alpha = smoothstep(1.0, 0.15, distance);
    if (alpha < 0.003) discard;
    frag_color = vec4(v_color.rgb, v_color.a * alpha);
}
