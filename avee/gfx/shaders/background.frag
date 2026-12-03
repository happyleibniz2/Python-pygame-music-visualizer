#version 330 core
in vec2 v_uv;
uniform vec2 u_resolution;
uniform float u_time;
uniform vec4 u_color_a;
uniform vec4 u_color_b;
uniform vec4 u_color_c;
uniform float u_beat;
uniform float u_energy;
uniform sampler2D u_cover;
uniform float u_has_cover;
uniform float u_cover_alpha;
uniform float u_vignette;
uniform float u_mode; // 0 cover_blur, 1 gradient, 2 grid
out vec4 frag_color;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

void main() {
    vec2 uv = v_uv;
    vec2 p = uv - 0.5;
    p.x *= u_resolution.x / max(u_resolution.y, 1.0);
    float t = u_time * 0.08;

    float wave = sin(p.x * 2.2 + t * 2.0) * 0.5 + sin(p.y * 3.1 - t * 1.4) * 0.5;
    float radial = length(p);
    vec3 color = mix(u_color_a.rgb, u_color_b.rgb, clamp(uv.y + wave * 0.18, 0.0, 1.0));
    float glow = exp(-radial * (2.4 - u_beat * 0.5));
    color = mix(color, u_color_c.rgb, glow * (0.35 + u_energy * 0.35));

    if (u_has_cover > 0.5 && u_mode < 0.5) {
        vec3 cover = texture(u_cover, uv).rgb;
        color = mix(color, cover, u_cover_alpha);
    }

    if (u_mode > 1.5) {
        // Subtle synthwave grid, below the visualizer elements.
        float horizon = 0.42;
        if (uv.y < horizon) {
            float depth = (horizon - uv.y) + 0.035;
            float grid_y = abs(fract(0.12 / depth + u_time * 0.08) - 0.5);
            float grid_x = abs(fract((uv.x - 0.5) / depth * 0.8) - 0.5);
            float line = (1.0 - smoothstep(0.0, 0.035, grid_y)) + (1.0 - smoothstep(0.0, 0.02, grid_x));
            color += u_color_c.rgb * line * 0.22 * smoothstep(0.0, 0.25, horizon - uv.y);
        }
        float sun = exp(-length((uv - vec2(0.5, 0.56)) * vec2(1.6, 1.0)) * 7.0);
        color += u_color_b.rgb * sun * 0.35;
    }

    float vignette = smoothstep(0.95, 0.25, radial);
    color *= mix(1.0, vignette, u_vignette);
    color += (hash(gl_FragCoord.xy + u_time) - 0.5) / 255.0;
    frag_color = vec4(color, 1.0);
}
