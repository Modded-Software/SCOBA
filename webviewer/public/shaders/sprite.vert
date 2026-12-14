// A texture sprite: one camera-facing quad at the instance's place, sized by
// its scale and the texture's aspect. The flipbook cell (u_cell, u_cellSize)
// selects one grid cell of the texture; a 1x1 grid shows the whole image.
attribute vec2 a_corner;
uniform mat4 u_VP;
uniform vec3 u_center;
uniform vec3 u_right;
uniform vec3 u_up;
uniform vec2 u_cell;
uniform vec2 u_cellSize;
varying vec2 v_uv;

void main() {
  vec3 world = u_center + a_corner.x * u_right + a_corner.y * u_up;
  vec2 local = vec2(a_corner.x * 0.5 + 0.5, 0.5 - a_corner.y * 0.5);
  v_uv = u_cell + local * u_cellSize;
  gl_Position = u_VP * vec4(world, 1.0);
}