// The room is built once. Bake the static parts into one indexed mesh, so the
// cost of a camera move doesn't scale with individual spokes, slats or tools.
import * as T from "./vendor/three.module.min.js";

const PI = Math.PI,
  turn = 2 * PI;
const steel = 0x8998ad,
  iron = 0x38445e,
  dark = 0x15182a,
  black = 0x080a15;
const copper = 0xff7451,
  birch = 0xb4785d,
  frame = 0x71433f;
const metal = 1,
  lit = 2,
  wood = 3,
  floor = 4;
const vec = (x, y, z) => new T.Vector3(x, y, z);
const up = vec(0, 1, 0);

function workshopParts() {
  const position = [],
    normal = [],
    paint = [],
    index = [];
  const cube = new T.BoxGeometry(),
    ball = new T.SphereGeometry(1, 16, 10);
  const cylinder = new T.CylinderGeometry(1, 1, 1, 12);
  const p = vec(),
    n = vec(),
    matrix = new T.Matrix4(),
    normals = new T.Matrix3();
  function stamp(geometry, center, size, tint, finish = 0, rotation = []) {
    const q = rotation.isQuaternion ? rotation : new T.Quaternion().setFromEuler(new T.Euler(...rotation));
    matrix.compose(center, q, size);
    normals.getNormalMatrix(matrix);
    const start = position.length / 3;
    const { position: coords, normal: axes } = geometry.attributes;
    for (let i = 0; i < coords.count; i++) {
      p.fromBufferAttribute(coords, i).applyMatrix4(matrix);
      n.fromBufferAttribute(axes, i).applyMatrix3(normals).normalize();
      position.push(p.x, p.y, p.z);
      normal.push(n.x, n.y, n.z);
      paint.push((tint >> 16) / 255, ((tint >> 8) & 255) / 255, (tint & 255) / 255, finish);
    }
    for (const i of geometry.index.array) index.push(start + i);
  }
  function box(x, y, z, w, h, d, color, finish, angles) {
    stamp(cube, vec(x, y, z), vec(w, h, d), color, finish, angles);
  }
  function oval(x, y, z, w, h, d, color, finish, angles) {
    stamp(ball, vec(x, y, z), vec(w, h, d), color, finish, angles);
  }
  function rod(a, b, radius, color = steel, finish = metal) {
    const v = vec(...a),
      w = vec(...b),
      delta = w.clone().sub(v);
    const size = vec(radius, delta.length(), radius);
    stamp(
      cylinder,
      v.lerp(w, 0.5),
      size,
      color,
      finish,
      new T.Quaternion().setFromUnitVectors(up, delta.normalize()),
    );
  }
  function pipe(points, radius, color, finish = metal) {
    const path = new T.CatmullRomCurve3(points.map((x) => vec(...x)));
    stamp(new T.TubeGeometry(path, points.length * 4, radius, 7), vec(), vec(1, 1, 1), color, finish);
  }
  function ring(x, y, z, radius, width, color, finish = metal, angle = 0, arc = turn) {
    stamp(new T.TorusGeometry(radius, width, 8, 40, arc), vec(x, y, z), vec(1, 1, 1), color, finish, [
      0,
      0,
      angle,
    ]);
  }
  function build() {
    const g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(position, 3));
    g.setAttribute("normal", new T.Float32BufferAttribute(normal, 3));
    g.setAttribute("paint", new T.Float32BufferAttribute(paint, 4));
    g.setIndex(index);
    return g;
  }
  return { box, rod, pipe, oval, ring, build };
}

// A stripped-down air-cooled four, facing the open bay.
function motorcycle({ box, rod, pipe, oval, ring }) {
  const x = -2.41,
    z = 1.53;
  const tire = 0x141422,
    alloy = 0xb4c1d1,
    enamel = 0xd03841;
  for (const side of [-1, 1]) {
    const cx = x + side * 1.08,
      cy = 0.52;
    ring(cx, cy, z, 0.421, 0.102, tire, 0);
    ring(cx, cy, z + 0.072, 0.375, 0.016, iron);
    ring(cx, cy, z + 0.077, 0.355, 0.017, alloy);
    ring(cx, cy, z - 0.073, 0.355, 0.017, steel);
    ring(cx, cy, z + 0.094, 0.423, 0.004, 0x5c5163, 0);
    ring(cx, cy, z + 0.09, 0.402, 0.005, 0x484252, 0);
    ring(cx, cy, z + 0.064, 0.205, 0.021, steel);
    ring(cx, cy, z + 0.065, 0.162, 0.009, iron);
    for (let i = 0; i < 18; i++) {
      const a = (turn * i) / 18,
        c = Math.cos(a),
        s = Math.sin(a);
      rod(
        [cx + 0.08 * c, cy + 0.08 * s, z - 0.04],
        [cx + 0.35 * Math.cos(a + 0.25), cy + 0.35 * Math.sin(a + 0.25), z + 0.05],
        0.007,
        alloy,
      );
      rod(
        [cx + 0.08 * c, cy + 0.08 * s, z + 0.05],
        [cx + 0.35 * Math.cos(a - 0.25), cy + 0.35 * Math.sin(a - 0.25), z - 0.04],
        0.006,
        steel,
      );
      if (i % 3 === 0) rod([cx, cy, z + 0.07], [cx + 0.205 * c, cy + 0.205 * s, z + 0.07], 0.018, steel);
    }
    rod([cx, cy, z - 0.12], [cx, cy, z + 0.122], 0.094, iron);
    rod([cx, cy, z + 0.122], [cx, cy, z + 0.144], 0.045, alloy);
    ring(cx, cy, z, 0.554, 0.041, side === 1 ? enamel : iron, metal, 0.25 * PI, 0.52 * PI);
  }
  for (const dz of [-0.135, 0.135]) {
    const plane = z + dz;
    rod([x - 1.08, 0.52, plane], [x - 0.15, 0.58, plane], 0.05, steel);
    rod([x - 1.08, 0.52, plane], [x - 0.79, 1.08, plane], 0.044, iron);
    for (let i = 0; i < 11; i++) {
      const d = 0.09 + i * 0.064;
      rod(
        [x - 1.08 + 0.29 * d, 0.52 + 0.56 * d, plane],
        [x - 1.076 + 0.29 * d, 0.528 + 0.56 * d, plane],
        0.06,
        alloy,
      );
    }
    rod([x + 1.08, 0.52, plane], [x + 0.67, 1.53, plane], 0.035, alloy);
    rod([x + 1.08, 0.52, plane], [x + 0.93, 0.9, plane], 0.057, iron);
    rod([x + 0.86, 1.06, plane], [x + 0.74, 1.36, plane], 0.046, 0xf5ac51);
    for (const [a, b] of [
      [
        [-1.26, 1.16],
        [0.7, 1.27],
      ],
      [
        [-0.88, 1.14],
        [-0.26, 0.39],
      ],
      [
        [-0.26, 0.39],
        [0.38, 0.39],
      ],
      [
        [0.38, 0.39],
        [0.69, 1.28],
      ],
      [
        [-0.29, 0.39],
        [0.18, 1.22],
      ],
      [
        [-0.88, 1.14],
        [-0.35, 0.9],
      ],
    ])
      rod([x + a[0], a[1], plane], [x + b[0], b[1], plane], 0.032, steel);
  }
  // Tank, knee cutouts, racing stripe, stitched saddle, tail lamp.
  oval(x + 0.25, 1.32, z, 0.48, 0.218, 0.263, enamel, metal, [0, 0, 0.1]);
  oval(x + 0.255, 1.367, z, 0.423, 0.158, 0.269, 0xf65c49, metal, [0, 0, 0.125]);
  oval(x + 0.09, 1.25, z + 0.166, 0.249, 0.09, 0.076, 0x811f39, metal, [0, 0, 0.03]);
  oval(x + 0.265, 1.398, z + 0.261, 0.156, 0.016, 0.013, 0xffdb99, metal, [0, 0, 0.11]);
  rod([x + 0.38, 1.534, z], [x + 0.38, 1.56, z], 0.075, alloy);
  box(x - 0.636, 1.18, z, 1.064, 0.104, 0.35, tire, 0, [0, 0, -0.06]);
  oval(x - 0.66, 1.215, z, 0.555, 0.079, 0.188, 0x442932, 0, [0, 0, -0.07]);
  for (let i = 0; i < 10; i++)
    rod(
      [x - 1.005 + i * 0.078, 1.301 - i * 0.005, z - 0.14],
      [x - 1.005 + i * 0.078, 1.301 - i * 0.005, z + 0.14],
      0.006,
      0x955846,
      0,
    );
  box(x - 1.22, 1.19, z, 0.17, 0.12, 0.34, iron, metal, [0, 0, -0.2]);
  box(x - 1.3, 1.22, z, 0.078, 0.065, 0.298, 0xff2840, lit);
  box(x - 0.455, 0.942, z, 0.48, 0.31, 0.32, 0x24243a, metal, [0, 0, -0.1]);
  // Finned block, four curved headers, crankcase and silencer.
  box(x + 0.11, 0.81, z, 0.57, 0.538, 0.39, iron, metal, [0, 0, -0.16]);
  for (let i = 0; i < 9; i++)
    box(x + 0.09 + i * 0.008, 0.77 + i * 0.038, z, 0.565, 0.015, 0.447, steel, metal, [0, 0, -0.115]);
  for (let i = 0; i < 4; i++) {
    const depth = z - 0.148 + i * 0.098;
    pipe(
      [
        [x + 0.37, 1, depth],
        [x + 0.52 + i * 0.024, 0.897, depth],
        [x + 0.47 + i * 0.022, 0.44, depth],
        [x + 0.22, 0.288, z + 0.14 + i * 0.041],
        [x - 0.39, 0.287, z + 0.25],
      ],
      0.037,
      i % 2 ? 0xd69a67 : 0xab774f,
    );
  }
  for (const [dx, y, r] of [
    [0.1, 0.587, 0.205],
    [-0.188, 0.606, 0.13],
  ]) {
    rod([x + dx, y, z - 0.22], [x + dx, y, z + 0.255], r, steel);
    ring(x + dx, y, z + 0.26, r * 0.8, 0.012, iron);
    rod([x + dx, y, z + 0.258], [x + dx, y, z + 0.276], r * 0.57, iron);
  }
  rod([x - 0.28, 0.28, z + 0.258], [x - 1.44, 0.503, z + 0.26], 0.081, steel);
  rod([x - 1.38, 0.49, z + 0.26], [x - 1.425, 0.501, z + 0.26], 0.09, iron);
  rod([x - 0.4, 0.47, z + 0.21], [x - 0.49, 0.018, z + 0.514], 0.025, iron);
  rod([x - 0.39, 0.51, z + 0.22], [x - 0.39, 0.51, z + 0.348], 0.027, tire);
  rod([x + 0.68, 1.52, z - 0.38], [x + 0.68, 1.52, z + 0.38], 0.023, alloy);
  for (const side of [-1, 1]) {
    const d = z + 0.34 * side;
    rod([x + 0.55, 1.515, d], [x + 0.68, 1.52, d], 0.034, tire);
    rod([x + 0.65, 1.52, d], [x + 0.75, 1.753, d + 0.075 * side], 0.013, steel);
    oval(x + 0.75, 1.76, d + 0.075 * side, 0.084, 0.057, 0.024, iron, metal, [0, 0.6, 0]);
    oval(x + 0.87, 1.265, z + 0.193 * side, 0.045, 0.041, 0.04, 0xff8837, lit);
  }
  rod([x + 0.756, 1.29, z], [x + 0.99, 1.29, z], 0.163, iron);
  oval(x + 0.983, 1.29, z, 0.06, 0.147, 0.147, 0xffdd9b, lit);
  pipe(
    [
      [x + 0.7, 1.49, z + 0.31],
      [x + 0.867, 1.22, z + 0.24],
      [x + 0.94, 0.795, z + 0.17],
      [x + 1.08, 0.56, z + 0.16],
    ],
    0.012,
    black,
    0,
  );
}

function structure({ box, rod, oval, pipe }) {
  box(0, -0.06, 1, 12, 0.12, 16, 0x57576a, floor);
  box(0, 4.52, 2, 12, 0.12, 14, frame, wood);
  for (let i = -7; i <= 7; i++) box(i * 0.78, 4.28, 2, 0.113, 0.36, 14, birch, wood);
  for (let i = -2; i <= 3; i++) box(0, 4.08, i * 2.48, 11.6, 0.2, 0.19, frame, wood);
  for (const side of [-1, 1]) {
    box(side * 5.8, 2.2, 2, 0.13, 4.5, 14, 0x805151, wood);
    for (let i = -5; i <= 10; i++) box(side * 5.66, 2.2, i * 0.8, 0.16, 4.5, 0.108, birch, wood);
    // Framed timber walls around the open door.
    box(side * 4.1, 2.2, -3.44, 3.43, 4.5, 0.15, 0x7c4c43, wood);
    for (let i = 0; i <= 6; i++) box(side * (2.48 + i * 0.54), 2.12, -3.27, 0.086, 4.24, 0.217, birch, wood);
    for (const y of [0.15, 1.08, 3.65]) box(side * 4.06, y, -3.17, 3.226, 0.119, 0.12, birch, wood);
    box(side * 2.43, 1.65, -3.18, 0.194, 3.3, 0.224, frame, wood);
    box(side * 2.321, 1.65, -3.14, 0.04, 3.3, 0.06, steel, metal);
    box(side * 2.32, 3.827, -0.812, 0.045, 0.066, 4.7, steel, metal);
    for (let j = 0; j < 4; j++)
      rod([side * 2.32, 3.845, -2.7 + j * 1.3], [side * 2.32, 4.21, -2.7 + j * 1.3], 0.026, iron);
    box(side * 4.78, 1.72, -1.84, 0.22, 3.45, 0.22, birch, wood);
    box(side * 4.78, 0.2, -1.84, 0.295, 0.4, 0.29, iron, metal);
    box(side * 4.78, 2.97, -1.84, 0.228, 0.165, 0.228, iron, metal);
    box(side * 4.33, 2.953, -1.84, 0.13, 1.21, 0.154, birch, wood, [0, 0, side * 0.77]);
    // Steel joint plates, fasteners and trim along the lintel.
    box(side * 4.78, 3.506, -1.692, 0.298, 0.349, 0.029, iron, metal);
    for (const y of [3.415, 3.587])
      for (const x of [4.68, 4.88]) rod([side * x, y, -1.681], [side * x, y, -1.656], 0.021, steel);
  }
  box(0, 3.761, -3.44, 11.5, 1.42, 0.161, frame, wood);
  box(0, 3.504, -1.84, 11.5, 0.317, 0.269, birch, wood);
  box(0, 3.7, -1.84, 11.5, 0.056, 0.289, frame, wood);
  for (let i = 0; i < 8; i++) {
    const depth = -2.911 + i * 0.583;
    box(0, 3.925, depth, 4.58, 0.046, 0.558, 0x34314a, metal);
    box(0, 3.866, depth - 0.245, 4.59, 0.081, 0.061, iron, metal);
    box(0, 3.832, depth, 0.075, 0.07, 0.491, steel, metal);
  }
  box(0, 3.348, -1.691, 9.282, 0.057, 0.05, dark, metal);
  // Slatted window and hanging jacket.
  box(-3.68, 2.068, -3.03, 1.64, 1.98, 0.181, iron, metal);
  box(-3.68, 2.068, -2.934, 1.45, 1.79, 0.014, 0x3d85b0, lit);
  for (let i = 0; i < 14; i++)
    box(-3.68, 1.272 + i * 0.124, -2.899, 1.465, 0.074, 0.071, iron, metal, [0.31, 0, 0]);
  box(-3.68, 2.07, -2.828, 0.054, 1.876, 0.085, birch, wood);
  box(-3.68, 1.086, -2.894, 1.88, 0.083, 0.35, birch, wood);
  oval(-2.79, 1.75, -2.912, 0.218, 0.523, 0.166, 0x364059);
  for (const side of [-1, 1]) {
    oval(-2.79 + side * 0.22, 1.752, -2.879, 0.083, 0.43, 0.12, 0x374463, 0, [0, 0, side * 0.134]);
    box(-2.79 + side * 0.103, 1.913, -2.746, 0.148, 0.047, 0.018, 0xd76d40, metal);
  }
  rod([-2.79, 1.293, -2.738], [-2.79, 2.201, -2.738], 0.012, steel);
  // Board slung from rafters, plus the suspended radiant heater.
  oval(-3.17, 3.88, 0.747, 1.72, 0.092, 0.47, 0x92d8d2, metal, [0, 0.24, -0.06]);
  for (const dx of [-0.85, 0.85]) {
    const x = -3.17 + dx,
      z = 0.747 - dx * 0.24;
    pipe(
      [
        [x, 4.29, z - 0.52],
        [x, 3.79, z - 0.404],
        [x, 3.704, z],
        [x, 3.742, z + 0.404],
        [x, 4.39, z + 0.52],
      ],
      0.041,
      copper,
    );
  }
  box(3.37, 3.875, 1.026, 1.94, 0.248, 0.691, iron, metal, [-0.42, 0, 0]);
  for (const x of [2.557, 4.183]) rod([x, 3.876, 1.055], [x, 4.439, 1.055], 0.023, steel);
  for (let i = 0; i < 3; i++)
    rod(
      [2.524, 3.619 + i * 0.062, 0.913 + i * 0.161],
      [4.216, 3.619 + i * 0.062, 0.913 + i * 0.161],
      0.029,
      0xff9059,
      lit,
    );
  for (let i = 0; i < 20; i++)
    box(2.52 + i * 0.09, 3.66, 1.087, 0.011, 0.023, 0.58, iron, metal, [-0.38, 0, 0]);
}

function workbench({ box, rod, ring, oval, pipe }) {
  const red = 0x963243;
  const handles = 0x9fabb9;
  function drawers(x, z, w, d, color) {
    box(x, 0.581, z, w, 1.047, d, color, metal);
    for (let i = 0; i < 6; i++) {
      const y = 0.208 + 0.16 * i;
      box(x, y, z + d / 2, w - 0.089, 0.137, 0.041, 0x212138, metal);
      box(x, y + 0.043, z + d / 2 + 0.03, w - 0.17, 0.024, 0.043, handles, metal);
      box(x - w * 0.36, y - 0.012, z + d / 2 + 0.024, 0.112, 0.041, 0.009, steel, metal);
    }
    for (const dx of [-1, 1])
      rod([x + dx * w * 0.4, 0.105, z + d * 0.24], [x + dx * w * 0.4, 0.105, z + d * 0.4], 0.092, black, 0);
  }
  drawers(3.007, 0.852, 1.156, 1.13, red);
  drawers(4.528, 0.852, 1.846, 1.13, dark);
  box(3.953, 1.16, 0.89, 3.136, 0.121, 1.294, 0xd48e57, wood);
  box(4.963, 0.566, -0.831, 1.273, 1.106, 2.72, dark, metal);
  box(4.963, 1.16, -0.831, 1.368, 0.121, 2.72, birch, wood);
  // Tool wall with open-end wrenches and a coiled extension lead.
  box(3.624, 1.969, -2.994, 2.018, 1.973, 0.131, iron, metal);
  for (let i = 0; i < 7; i++) {
    const x = 2.82 + i * 0.241,
      y = 2.643 - i * 0.062;
    const length = 0.634 - i * 0.043;
    rod([x, y, -2.861], [x, y - length, -2.861], 0.031, steel);
    ring(x, y, -2.861, 0.065, 0.022, steel, metal, 0.773, turn - 1.546);
    ring(x, y - length, -2.861, 0.05, 0.017, steel);
    box(x, y - 0.189, -2.851, 0.047, 0.245, 0.049, i % 3 === 0 ? copper : dark, metal);
  }
  for (let i = 0; i < 4; i++)
    ring(5.159 + 0.024 * i, 2.177 - 0.014 * i, -2.846 + i * 0.039, 0.366 - 0.014 * i, 0.025, copper, 0);
  pipe(
    [
      [5.41, 2.42, -2.825],
      [5.551, 1.678, -2.645],
      [5.342, 1.369, -2.41],
      [5.382, 1.131, -2.189],
    ],
    0.016,
    copper,
  );
  // Workshop shelves, storage bins and cans.
  for (const y of [1.397, 1.854, 2.37, 2.9]) {
    box(-5.23, y, -0.11, 0.72, 0.066, 2.94, frame, wood);
    for (let i = 0; i < 7; i++) {
      const z = -1.23 + i * 0.381;
      const color = [0x394968, 0x53404d, iron, 0x474562][i % 4];
      box(-5.22, y + 0.191, z, 0.537, 0.308, 0.341, color, metal);
      box(-4.947, y + 0.217, z, 0.018, 0.069, 0.138, steel, 0);
    }
  }
  // Outlet, shelf labels, precision drivers and the vise at the end of the bench.
  for (let i = 0; i < 7; i++) {
    const x = 2.859 + i * 0.136;
    rod([x, 1.201, -2.831], [x, 1.656, -2.831], 0.011, steel);
    rod([x, 1.47, -2.831], [x, 1.688, -2.831], 0.039, i % 2 === 0 ? copper : steel);
  }
  box(3.29, 1.435, -2.821, 1.099, 0.068, 0.112, iron, metal);
  box(4.184, 1.428, -2.871, 0.342, 0.176, 0.041, 0xcda590, metal);
  for (const x of [4.096, 4.253]) rod([x, 1.428, -2.844], [x, 1.428, -2.82], 0.047, dark, 0);
  box(2.535, 1.241, 1.233, 0.295, 0.065, 0.283, iron, metal);
  box(2.535, 1.339, 1.233, 0.234, 0.158, 0.214, red, metal);
  for (const x of [2.426, 2.647]) box(x, 1.433, 1.233, 0.083, 0.105, 0.192, steel, metal);
  rod([2.323, 1.336, 1.231], [2.726, 1.336, 1.231], 0.024, steel);
  rod([2.339, 1.203, 1.231], [2.339, 1.389, 1.231], 0.016, steel);
  // Display and pair of near-field speakers.
  box(3.641, 1.297, 0.5, 0.581, 0.045, 0.3, iron, metal);
  box(3.641, 1.618, 0.5, 0.101, 0.692, 0.073, steel, metal);
  box(3.641, 2.07, 0.567, 1.52, 0.9, 0.103, black, metal);
  box(3.641, 2.07, 0.622, 1.425, 0.792, 0.016, 0x10102b, lit);
  for (let i = 0; i < 9; i++) box(3.641, 1.778 + i * 0.068, 0.636, 1.304, 0.005, 0.006, 0x224361, lit);
  for (const x of [2.71, 4.585]) {
    box(x, 1.535, 0.582, 0.302, 0.612, 0.372, dark, metal);
    for (const [y, r] of [
      [1.449, 0.106],
      [1.708, 0.061],
    ]) {
      rod([x, y, 0.754], [x, y, 0.794], r, black, 0);
      ring(x, y, 0.787, r, 0.009, steel);
      oval(x, y, 0.798, r * 0.5, r * 0.5, 0.033, iron, metal);
    }
  }
  box(3.671, 1.271, 1.145, 1.015, 0.044, 0.354, dark, metal);
  for (let i = 0; i < 13; i++)
    for (let j = 0; j < 4; j++)
      box(3.248 + i * 0.07, 1.304, 1.036 + j * 0.071, 0.061, 0.015, 0.061, steel, metal);
  for (let i = 0; i < 3; i++) {
    const x = 4.86 + 0.193 * i,
      y = 1.54 + 0.085 * i;
    rod([x, 1.22, 0.881], [x, y, 0.881], 0.088, [copper, steel, red][i], 0);
    rod([x, y, 0.881], [x, y + 0.064, 0.881], 0.052, black);
    rod([x, y - 0.116, 0.881], [x, y - 0.07, 0.881], 0.091, steel);
  }
  // Hinged task light.
  rod([3, 1.22, 0.45], [2.829, 2.67, 0.489], 0.028, iron);
  rod([2.829, 2.67, 0.489], [3.342, 2.836, 0.59], 0.027, steel);
  oval(3.39, 2.79, 0.589, 0.175, 0.088, 0.14, 0xad5346, metal, [0, 0, -0.244]);
  oval(3.37, 2.728, 0.589, 0.139, 0.055, 0.131, 0xffcf8c, lit, [0, 0, -0.244]);
}

export function buildWorkshop() {
  const parts = workshopParts();
  structure(parts);
  workbench(parts);
  motorcycle(parts);
  return parts.build();
}
