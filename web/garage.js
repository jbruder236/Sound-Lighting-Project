import * as T from "./vendor/three.module.min.js";
import { buildWorkshop } from "./workshop.js";

const clamp = T.MathUtils.clamp;
const vertex = `
  attribute vec4 paint;
  varying vec4 ink;
  varying vec3 pos, axis;
  void main() {
    pos = position;
    axis = normal;
    ink = paint;
    gl_Position = projectionMatrix * viewMatrix * vec4(position,1.);
  }`;

// Bake the room only when the camera moves. The three attachments store the
// fixed light, response to the overhead strip and response to the two drops.
// Alpha on each response stores its location along the electrical run.
const fragment = `
  precision highp float;
  layout(location=1) out vec4 overhead;
  layout(location=2) out vec4 sides;
  varying vec4 ink;
  varying vec3 pos, axis;
  float hash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * .1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }
  float noise(vec2 p) {
    vec2 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i), hash(i+vec2(1,0)), f.x),
               mix(hash(i+vec2(0,1)), hash(i+vec2(1)), f.x), f.y);
  }
  float sq(float x) { return x*x; }
  float shadow(vec2 center, vec2 scale) {
    vec2 d=(pos.xz-center)/scale;
    return 1.-.89*exp(-dot(d,d));
  }
  void main(){
    vec3 n=normalize(axis);
    vec3 eye=normalize(cameraPosition-pos);
    vec3 base=ink.rgb;
    float metal=1.-step(.1,abs(ink.a-1.));
    float facing=max(0.,dot(n,eye));
    float rim=pow(1.-facing,3.);
    float grain=hash(gl_FragCoord.xy);
    float x=pos.x, y=pos.y, z=pos.z;
    vec3 toBeam=vec3(clamp(x,-4.8,4.8),3.39,-1.66)-pos;
    vec3 drop=vec3(x>0. ? 4.865 : -4.65,clamp(y,1.18,3.39),-1.66)-pos;
    float along=.15+.69*clamp((4.865-x)/9.515,0.,1.);
    float end=x>0. ? .15*clamp((y-1.18)/2.21,0.,1.)
                    : .84+.16*clamp((3.39-y)/2.21,0.,1.);
    float line=(.33+.67*max(0.,dot(n,normalize(toBeam))))*2.4/(.55+dot(toBeam,toBeam));
    float post=(.35+.65*max(0.,dot(n,normalize(drop))))*2.2/(.6+dot(drop,drop));
    vec3 sky=vec3(.145,.171,.289)+vec3(.20,.26,.331)*max(n.y,0.);
    sky+=vec3(.23,.145,.245)*max(0.,dot(n,normalize(vec3(-1.,.3,.35))));
    vec3 door=normalize(vec3(-x,1.8-y,-4.1-z));
    float edge=max(0.,dot(n,door));
    vec3 tint=vec3(.67,.225,.214)*edge;
    vec3 task=vec3(3.37,2.72,.59)-pos;
    vec3 amber=vec3(1.,.55,.22)*max(0.,dot(n,normalize(task)))/(.45+dot(task,task));
    if(abs(ink.a-3.)<.1) {
      vec2 uv=vec2(x+z,y+z*.026);
      if(abs(n.y)>.7) uv=vec2(z,x);
      float fiber=noise(uv*vec2(3.,125.))*.3+noise(uv*vec2(1.6,24.))*.27;
      base*=.72+fiber;
    }
    vec3 col=base*(sky+tint+amber);
    col=col/(1.+.47*col);
    float edgeLight=(.048+metal*.235)*rim;
    col+=edgeLight*vec3(.32,.68,1.);
    vec3 reflectance=.8*(base+.045+.12*metal);
    vec3 beam=line*reflectance;
    vec3 side=post*reflectance+edgeLight;
    if(metal>.5) {
      vec3 r=reflect(-eye,n);
      float polished=pow(max(r.y,0.),14.);
      col+=polished*vec3(.23,.33,.37);
      beam+=polished*.29;
      col+=pow(max(0.,dot(r,door)),16.)*vec3(.82,.32,.2);
      col+=.14*vec3(.58,.8,1.)*exp(-42.*sq(r.y-.22));
    }
    if(abs(ink.a-4.)<.1) {
      // Broken reflections stretch along polished concrete, with contact
      // shadows beneath the cabinet, tires and frame.
      vec2 uv=pos.xz;
      float marks=noise(uv*vec2(5.,98.))*.53+noise(uv*vec2(12.,36.))*.3+.17*grain;
      float streak=x+(marks-.5)*.56-.14*eye.x;
      float sun=exp(-sq((streak-.13)/.78))*.62+exp(-sq(x/2.23))*.22;
      float joint=step(.009,min(abs(mod(x+1.4,2.8)),abs(mod(z+.8,2.8))));
      col=vec3(.083,.093,.151)*(.53+marks*.76)+.021*grain;
      col+=(vec3(.99,.32,.18)*sun+vec3(.4,.195,.48)*exp(-sq(x/2.9)))*
           (marks*.71+.15)*exp(-.245*(z+3.45));
      beam=vec3((.091+.215*marks)*exp(-sq((z-1.36)/1.95))
            +(.1+.37*marks)*exp(-sq((z-3.96+marks*.59)/.115)));
      side=vec3((.17+.37*marks)*exp(-sq((abs(streak)-3.75)/1.14)));
      float light=.57+.43*joint;
      float bikeShadow=(x+2.45)-(z-1.45)*-.55;
      light*=1.-.63*exp(-sq(bikeShadow/1.45)-sq((z-2.31)/1.26));
      light*=shadow(vec2(-2.41,1.54),vec2(1.64,.43))*shadow(vec2(3.91,.92),vec2(1.88,.77));
      light*=shadow(vec2(-3.49,1.55),vec2(.48,.23))*shadow(vec2(-1.33,1.55),vec2(.48,.23));
      col*=light;
      beam*=light;
      side*=light;
    }
    if(abs(ink.a-2.)<.1) {
      col=base;
      side=beam=vec3(0.);
    }
    col*=.78+.22*smoothstep(0.,.44,y+step(3.99,ink.a));
    col+=.014*(grain-.5);
    col*=1.-.32*smoothstep(4.22,6.52,abs(x))-.15*smoothstep(3.65,4.48,y);
    gl_FragColor=vec4(col,1.);
    overhead=vec4(beam*.5,along);
    sides=vec4(side*.5,end);
  }`;

// Keep the depth of the actual scene, so cabinet edges and bike parts
// correctly occlude the luminous strip and the spectrum display.
function relight(target, strip) {
  const [base, overhead, sides] = target.textures;
  const material = new T.ShaderMaterial({
    uniforms: {
      strip,
      base: { value: base },
      overhead: { value: overhead },
      sides: { value: sides },
      depthMap: { value: target.depthTexture },
    },
    vertexShader: `
      varying vec2 at;
      void main() {
        at=uv;
        gl_Position=vec4(position.xy,0.,1.);
      }`,
    fragmentShader: `
      uniform sampler2D strip, base, overhead, sides, depthMap;
      varying vec2 at;
      vec3 reflectLight(vec4 sampleAt) {
        return 2.*sampleAt.rgb*texture2D(strip,vec2(sampleAt.a,.75)).rgb;
      }
      void main() {
        float depth=texture2D(depthMap,at).r;
        if (depth>=1.) discard;
        vec3 direct=texture2D(base,at).rgb;
        vec3 glow=reflectLight(texture2D(overhead,at))+reflectLight(texture2D(sides,at));
        gl_FragColor=vec4(direct+glow/(1.+.47*glow),1.);
        gl_FragDepth=depth;
      }`,
  });
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2), material);
  quad.frustumCulled = false;
  quad.renderOrder = -1;
  return quad;
}

// All scenery beyond the threshold is local artwork. A distant sky and
// foreground tree silhouettes sit at different depths behind the door.
function horizon(scene) {
  let seed = 7589;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  function plane(w, h, depth, center, transparent, paint) {
    const c = document.createElement("canvas");
    c.width = 3072;
    c.height = 768;
    const ctx = c.getContext("2d");
    paint(ctx);
    const map = new T.CanvasTexture(c);
    map.colorSpace = T.SRGBColorSpace;
    const mat = new T.MeshBasicMaterial({ map, transparent, alphaTest: 0.1, depthWrite: !transparent });
    const mesh = new T.Mesh(new T.PlaneGeometry(w, h), mat);
    mesh.position.set(0, center, depth);
    scene.add(mesh);
  }
  plane(68, 17, -27, 1.5, false, (c) => {
    const sky = c.createLinearGradient(0, 0, 0, 484);
    for (const [stop, color] of [
      [0, "#111333"],
      [0.4, "#363273"],
      [0.6, "#9b4c96"],
      [0.78, "#fe706e"],
      [0.91, "#ffb86b"],
      [1, "#6d4bb2"],
    ])
      sky.addColorStop(stop, color);
    c.fillStyle = sky;
    c.fillRect(0, 0, 3072, 768);
    for (let i = 0; i < 980; i++) {
      c.fillStyle = `rgba(255,239,222,${random() * 0.7})`;
      c.fillRect(random() * 3072, random() * 345, random() * 2 + 0.5, 1.3);
    }
    const sx = 1563,
      sy = 339;
    const aura = c.createRadialGradient(sx, sy, 25, sx, sy, 237);
    aura.addColorStop(0, "#ff9966");
    aura.addColorStop(1, "#ff765000");
    c.fillStyle = aura;
    c.fillRect(sx - 237, sy - 237, 474, 474);
    c.save();
    c.beginPath();
    c.arc(sx, sy, 68, 0, 2 * Math.PI);
    c.clip();
    const disc = c.createLinearGradient(0, 270, 0, 408);
    disc.addColorStop(0, "#fffbc1");
    disc.addColorStop(0.5, "#ffbf6e");
    disc.addColorStop(1, "#ff6773");
    c.fillStyle = disc;
    c.fillRect(sx - 72, sy - 70, 144, 65);
    for (let i = 0; i < 7; i++) c.fillRect(sx - 72, sy - 4 + i * 11, 144, 10 - i);
    c.restore();
    for (let i = 0; i < 97; i++) {
      c.fillStyle = random() < 0.46 ? "#f6a2a045" : "#79458a4a";
      c.fillRect(random() * 3072, 205 + random() * 160, random() * 145, random() * 2 + 0.65);
    }
    for (let j = 0; j < 4; j++) {
      c.fillStyle = ["#bf5079", "#773d82", "#432f69", "#181d41"][j];
      c.beginPath();
      c.moveTo(0, 768);
      for (let x = 0; x < 3100; x += 8) {
        const i = x - 1536;
        const peak = Math.min(1, Math.abs(i) / 260);
        c.lineTo(
          x,
          377 +
            j * 22 -
            peak * (57 + Math.sin(i * 0.022 + j) * 33 + Math.sin(i * 0.046 + j * 3) * 19) +
            random() * 12,
        );
      }
      c.lineTo(3100, 768);
      c.fill();
    }
    for (let i = 0; i < 1300; i++) {
      const x = random() * 3072;
      c.fillStyle = random() < 0.6 ? "#ff9569" : "#ffdc96";
      c.fillRect(
        x,
        450 + random() * 26 - Math.min(1, Math.abs(x - 1536) / 260) * 41,
        random() * 4 + 0.55,
        random() * 1.8 + 0.6,
      );
    }
  });
  plane(32, 8, -10, 1.4, true, (c) => {
    c.fillStyle = "#0b1129";
    c.fillRect(0, 482, 3072, 286);
    for (let i = 0; i < 480; i++) {
      const x = random() * 3072;
      const h = Math.min(1, Math.abs(x - 1536) / 315) ** 2 * (92 + random() * 158) + random() * 28;
      for (let j = 0; j < 7; j++) {
        const w = h * (0.034 + j * 0.014);
        const y = 489 - h + j * 0.124 * h;
        c.beginPath();
        c.moveTo(x, y);
        c.lineTo(x - w, y + 0.218 * h);
        c.lineTo(x - w * 0.5, y + 0.196 * h);
        c.lineTo(x - w * 1.18, y + 0.258 * h);
        c.lineTo(x + w, y + 0.247 * h);
        c.lineTo(x + w * 0.6, y + 0.196 * h);
        c.lineTo(x + w * 0.81, y + 0.216 * h);
        c.fill();
      }
    }
    for (const x of [1309, 1692, 1867]) {
      const y = x === 1692 ? 368 : 315;
      c.fillRect(x, y, 5, 490 - y);
      c.fillRect(x - 24, y + 13, 53, 4);
      for (let i = 0; i < 3; i++) {
        c.lineWidth = 1.3;
        c.strokeStyle = "#15152c";
        c.beginPath();
        c.moveTo(x - 21 + i * 23, y + 12);
        c.quadraticCurveTo(
          x + 163,
          y + 87,
          x + (x === 1309 ? 383 : 175) - 21 + i * 23,
          (x === 1309 ? 368 : 315) + 12,
        );
        c.stroke();
      }
    }
  });
  const asphalt = new T.Mesh(new T.PlaneGeometry(37, 14), new T.MeshBasicMaterial({ color: 0x171630 }));
  asphalt.rotation.x = -Math.PI / 2;
  asphalt.position.set(0, -0.04, -10.3);
  scene.add(asphalt);
}

// Each segment carries its electrical start/end fraction. The luminous core
// uses unfiltered commands, while the halo uses the second, softer row.
function lightStrip(scene, uniform) {
  const route = [
    [0, 4.865, 1.18, -1.66],
    [0.15, 4.865, 3.38, -1.66],
    [0.64, -1.89, 3.38, -1.66],
    [0.84, -4.65, 3.38, -1.66],
    [1, -4.65, 1.18, -1.66],
  ];
  const material = new T.ShaderMaterial({
    uniforms: { strip: uniform },
    transparent: true,
    blending: T.AdditiveBlending,
    depthWrite: false,
    side: T.DoubleSide,
    forceSinglePass: true,
    vertexShader: `
      varying vec2 at;
      attribute vec3 path;
      void main(){
        at=uv;
        vec3 across=normalize(cross(path,cameraPosition-position));
        vec3 p=position+across*uv.y*.49;
        gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
      }`,
    fragmentShader: `
      uniform sampler2D strip;
      varying vec2 at;
      void main(){
        float d=abs(at.y);
        vec3 led=texture2D(strip,vec2(at.x,.25)).rgb;
        vec3 soft=texture2D(strip,vec2(at.x,.75)).rgb;
        float power=max(led.r,max(led.g,led.b));
        float aa=max(fwidth(d),.001);
        float core=1.-smoothstep(.024-aa*.43,.024+aa*.62,d);
        vec3 c=led*(core*1.9+exp(-d*22.)*.92)+core*vec3(power*.94);
        c+=soft*.63*exp(-5.8*d);
        gl_FragColor=vec4(c,1.);
      }`,
  });
  const points = [],
    path = [],
    uv = [],
    indices = [];
  for (let i = 1; i < route.length; i++) {
    const [a, ...start] = route[i - 1],
      [b, ...end] = route[i];
    const base = points.length / 3;
    const delta = end.map((v, j) => v - start[j]);
    points.push(...start, ...start, ...end, ...end);
    for (let j = 0; j < 4; j++) path.push(...delta);
    uv.push(a, -1, a, 1, b, -1, b, 1);
    indices.push(base, base + 1, base + 2, base + 1, base + 3, base + 2);
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute("position", new T.Float32BufferAttribute(points, 3));
  geometry.setAttribute("path", new T.Float32BufferAttribute(path, 3));
  geometry.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
  geometry.setIndex(indices);
  const mesh = new T.Mesh(geometry, material);
  mesh.renderOrder = 2;
  scene.add(mesh);
}

function updateStrip(uniform, colors) {
  const count = Math.max(1, colors.length);
  if (uniform.value?.image.width !== count) {
    uniform.value?.dispose();
    uniform.value = new T.DataTexture(new Uint8Array(count * 8), count, 2);
  }
  const data = uniform.value.image.data;
  for (let i = 0; i < count; i++) {
    const value = parseInt(colors[i]?.slice(1) || "0", 16);
    const rgb = [value >> 16, (value >> 8) & 255, value & 255];
    const peak = Math.max(...rgb);
    const gain = peak ? (peak / 255) ** -0.62 : 0;
    for (let j = 0; j < 3; j++) data[4 * i + j] = Math.round(rgb[j] * gain);
    data[4 * i + 3] = 255;
  }
  const radius = Math.ceil(count * 0.045);
  for (let j = 0; j < 3; j++) {
    let total = 0;
    for (let i = 0; i < radius; i++) total += data[4 * i + j];
    for (let i = 0; i < count; i++) {
      if (i + radius < count) total += data[4 * (i + radius) + j];
      if (i > radius) total -= data[4 * (i - radius - 1) + j];
      const n = Math.min(count, i + 1 + radius) - Math.max(0, i - radius);
      data[4 * (count + i) + j] = Math.round(total / n);
    }
  }
  uniform.value.needsUpdate = true;
}

// Small, depth-tested pools of lens glow for the independent workshop lights.
// Keep these separate from telemetry so blackout never leaves a lit LED run.
function lamps(scene) {
  const disc = document.createElement("canvas");
  disc.width = disc.height = 96;
  const ctx = disc.getContext("2d");
  const glow = ctx.createRadialGradient(48, 48, 0, 48, 48, 48);
  for (const [radius, opacity] of [
    [0, 0.83],
    [0.15, 0.43],
    [0.37, 0.151],
    [1, 0],
  ])
    glow.addColorStop(radius, "rgba(255,255,255," + opacity + ")");
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 96, 96);
  const map = new T.CanvasTexture(disc);
  for (const [x, y, z, size, color] of [
    [-1.36, 1.29, 1.62, 0.93, 0xffb45e],
    [-3.73, 1.22, 1.68, 0.58, 0xff2547],
    [3.38, 2.702, 0.691, 0.78, 0xffbf74],
  ]) {
    const lamp = new T.Sprite(
      new T.SpriteMaterial({
        map,
        color,
        transparent: true,
        blending: T.AdditiveBlending,
        depthWrite: false,
      }),
    );
    lamp.position.set(x, y, z);
    lamp.scale.set(size, size, 1);
    scene.add(lamp);
  }
}

function controls(canvas, camera, repaint) {
  const contacts = new Map();
  const hint = document.getElementById("orbit-hint");
  let yaw = -0.042,
    pitch = 0.067,
    zoom = 1,
    roll = 0;
  const gesture = () => {
    const [a, b] = contacts.values();
    return { length: Math.hypot(a.x - b.x, a.y - b.y), angle: Math.atan2(a.y - b.y, a.x - b.x) };
  };
  function move(dx, dy, scale = 1, twist = 0) {
    yaw = clamp(yaw + dx, -0.46, 0.46);
    // At this orbit radius, keep the lens below the lowest crossbeam (y=3.98).
    pitch = clamp(pitch + dy, -0.11, 0.2);
    zoom = clamp(zoom * scale, 0.84, 1.64);
    roll = clamp(roll + twist, -0.24, 0.24);
    hint.hidden = true;
    repaint();
  }
  function reset() {
    yaw = -0.042;
    pitch = 0.067;
    zoom = 1;
    roll = 0;
    repaint();
  }
  canvas.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || contacts.size >= 2) return;
    canvas.setPointerCapture(e.pointerId);
    contacts.set(e.pointerId, { x: e.clientX, y: e.clientY });
  });
  canvas.addEventListener("pointermove", (e) => {
    const prev = contacts.get(e.pointerId);
    if (!prev) return;
    const before = contacts.size === 2 ? gesture() : null;
    contacts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (before) {
      const after = gesture();
      const twist = after.angle - before.angle;
      if (before.length > 4 && after.length > 4)
        move(0, 0, after.length / before.length, Math.atan2(Math.sin(twist), Math.cos(twist)));
    } else if (e.shiftKey) move(0, 0, 1, (e.clientX - prev.x) / canvas.clientWidth);
    else move((prev.x - e.clientX) / canvas.clientWidth, ((e.clientY - prev.y) * 0.62) / canvas.clientHeight);
  });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"])
    canvas.addEventListener(type, (e) => contacts.delete(e.pointerId));
  canvas.addEventListener(
    "wheel",
    (e) => {
      if (!document.fullscreenElement && !e.ctrlKey && document.activeElement !== canvas) return;
      e.preventDefault();
      move(0, 0, Math.exp(-clamp(e.deltaY, -100, 100) * 0.002));
    },
    { passive: false },
  );
  canvas.addEventListener("keydown", (e) => {
    const arrows = {
      ArrowLeft: [-0.065, 0],
      ArrowRight: [0.065, 0],
      ArrowUp: [0, 0.04],
      ArrowDown: [0, -0.04],
      q: [0, 0, 1, -0.04],
      e: [0, 0, 1, 0.04],
      "+": [0, 0, 1.12],
      "=": [0, 0, 1.12],
      "-": [0, 0, 1 / 1.12],
    };
    if (e.key === "Home") reset();
    else if (Object.hasOwn(arrows, e.key)) move(...arrows[e.key]);
    else return;
    e.preventDefault();
  });
  document.getElementById("reset-camera").onclick = reset;
  document.getElementById("zoom-in").onclick = () => move(0, 0, 1.12);
  document.getElementById("zoom-out").onclick = () => move(0, 0, 1 / 1.12);
  return (aspect) => {
    camera.aspect = aspect;
    const angle = Math.atan(Math.max(0.293, 0.606 / Math.max(aspect, 0.77)) / zoom);
    camera.fov = (angle * 360) / Math.PI;
    const radius = 9.58;
    camera.position.set(
      radius * Math.sin(yaw) * Math.cos(pitch),
      1.7 + radius * Math.sin(pitch),
      radius * Math.cos(yaw) * Math.cos(pitch) - 0.5,
    );
    camera.lookAt(0, 1.7, -0.5);
    camera.rotateZ(roll);
    camera.updateProjectionMatrix();
  };
}

export function createGarage(canvas, context, repaint) {
  // Some browsers accept failIfMajorPerformanceCaveat even on SwiftShader.
  // Use a smaller buffer while orbiting on a software renderer, then refine.
  const info = context.getExtension("WEBGL_debug_renderer_info");
  const software =
    info &&
    /swiftshader|llvmpipe|softpipe|software rasterizer|basic render driver/i.test(
      context.getParameter(info.UNMASKED_RENDERER_WEBGL),
    );
  const renderer = new T.WebGLRenderer({ canvas, context, antialias: false, alpha: false });
  const scene = new T.Scene();
  scene.background = new T.Color(0x101225);
  const camera = new T.PerspectiveCamera(38, 2, 0.1, 80);
  const room = new T.Scene();
  const cache = new T.WebGLRenderTarget(1, 1, {
    count: 3,
    depthTexture: new T.DepthTexture(1, 1),
    samples: software ? 0 : 2,
  });
  let changed = true,
    moving = false,
    settle;
  const position = controls(canvas, camera, () => {
    changed = true;
    if (software) {
      moving = true;
      clearTimeout(settle);
      settle = setTimeout(() => {
        moving = false;
        changed = true;
        repaint();
      }, 180);
    }
    repaint();
  });
  const strip = { value: null };
  updateStrip(strip, []);
  const material = new T.ShaderMaterial({
    vertexShader: vertex,
    fragmentShader: fragment,
  });
  room.add(new T.Mesh(buildWorkshop(), material));
  scene.add(relight(cache, strip));
  horizon(scene);
  lamps(scene);
  lightStrip(scene, strip);
  const bars = [0xff4f58, 0xffb541, 0x8fdc83, 0x49e8f3, 0x4b91ff, 0xe074fc].map((color, i) => {
    const mesh = new T.Mesh(new T.BoxGeometry(0.154, 1, 0.009), new T.MeshBasicMaterial({ color }));
    mesh.position.set(3.098 + i * 0.217, 1.778, 0.646);
    scene.add(mesh);
    return mesh;
  });
  let failed = false,
    signature = "";
  renderer.debug.onShaderError = (gl, program, vs, fs) => {
    failed = true;
    console.warn(
      "Garage shader",
      gl.getProgramInfoLog(program),
      gl.getShaderInfoLog(vs),
      gl.getShaderInfoLog(fs),
    );
  };
  return {
    draw(colors, bands) {
      const w = canvas.clientWidth,
        h = canvas.clientHeight;
      if (!w || !h) return;
      const budget = moving ? 160000 : software ? 1150000 : 2100000;
      const scale = Math.min(
        Math.max(software && !moving ? 1.2 : 1, devicePixelRatio || 1),
        1.6,
        Math.sqrt(budget / (w * h)),
      );
      const width = Math.round(w * scale),
        height = Math.round(h * scale);
      if (canvas.width !== width || canvas.height !== height) {
        renderer.setSize(width, height, false);
        cache.setSize(width, height);
        changed = true;
      }
      const key = width + "x" + height + colors.join("") + (bands || []).join(",");
      if (!changed && key === signature) return;
      if (changed) {
        position(w / h);
        renderer.setRenderTarget(cache);
        renderer.render(room, camera);
        renderer.setRenderTarget(null);
        changed = false;
      }
      signature = key;
      updateStrip(strip, colors);
      bars.forEach((bar, i) => {
        const value = Number.isFinite(bands?.[i]) ? clamp(bands[i], 0, 1) : 0;
        bar.visible = value > 0;
        bar.scale.y = Math.sqrt(value) * 0.58;
        bar.position.y = 1.779 + bar.scale.y * 0.5;
      });
      renderer.render(scene, camera);
      if (failed) throw Error("WebGL shader compilation failed");
    },
  };
}
