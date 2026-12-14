// The sprite's texel: its colour and alpha, or a flat pick colour. A nearly
// transparent texel is dropped so the quad's empty corners do not draw.
precision highp float;

uniform sampler2D u_texture;
uniform float u_highlight;
uniform vec4 u_pick;
varying vec2 v_uv;

void main() {
  if (u_pick.a > 0.0) {
    gl_FragColor = u_pick;
    return;
  }
  vec4 c = texture2D(u_texture, v_uv);
  if (c.a < 0.02) discard;
  gl_FragColor = vec4(c.rgb + u_highlight, c.a);
}