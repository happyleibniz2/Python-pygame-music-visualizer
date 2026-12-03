#version 330 core
in vec2 v_uv;
uniform sampler2D u_texture;
uniform vec2 u_direction;
uniform vec4 u_split0;
uniform vec4 u_split1;
uniform vec4 u_split2;
out vec4 frag_color;
void main() {
    vec4 color0 = texture(u_texture, v_uv + u_direction);
    vec4 color1 = texture(u_texture, v_uv);
    vec4 color2 = texture(u_texture, v_uv - u_direction);
    vec4 result;
    result.r = color0.r * u_split0.r + color1.r * u_split1.r + color2.r * u_split2.r;
    result.g = color0.g * u_split0.g + color1.g * u_split1.g + color2.g * u_split2.g;
    result.b = color0.b * u_split0.b + color1.b * u_split1.b + color2.b * u_split2.b;
    result.a = max(color0.a, max(color1.a, color2.a));
    frag_color = result;
}
