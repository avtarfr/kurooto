/* Kurooto's eye, alone. The same organ the dashboard draws (src/kurooto/web/static/being.js: one big eye, two rings
   carrying seventeen small ones), lifted out so the site can show it live. It looks at the pointer. It reads nothing
   but where that is, and sends nothing anywhere. Needs THREE (three.min.js) on the page. */
(function () {
  const NOISE = `float h3(vec3 q){return fract(sin(dot(q,vec3(127.1,311.7,74.7)))*43758.5453);}float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 x){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*n3(x);x*=2.03;a*=.5;}return s;}`;
  const VS = `varying vec3 n;varying vec3 v;varying vec3 w;void main(){w=position;vec4 m=modelViewMatrix*vec4(position,1.);n=normalize(normalMatrix*normal);v=-m.xyz;gl_Position=projectionMatrix*m;}`;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), ease = (k) => 1 - Math.pow(1 - k, 3);

  window.kurootoEye = function (canvas, opt) {
    opt = opt || {};
    const T = window.THREE; if (!T) return null;
    let R; try { R = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" }); } catch (e) { return null; }
    R.setClearColor(0x000000, 0);
    const scene = new T.Scene(), cam = new T.PerspectiveCamera(30, 1, .1, 20); cam.position.set(0, 0, 3.72);
    const light = { skin: { value: 0 }, ball: { value: 1 } };

    // the skin: etched, veined, mottled (being.js flesh(), without the parts only the dashboard uses)
    const skin = () => new T.ShaderMaterial({ uniforms: { dm: light.skin }, side: T.DoubleSide, vertexShader: VS, fragmentShader: `uniform float dm;varying vec3 n;varying vec3 v;varying vec3 w;${NOISE}
      void main(){vec3 N=normalize(n);if(!gl_FrontFacing)N=-N;vec3 V=normalize(v),L=normalize(vec3(.4,.8,.6));float ndl=max(0.,dot(N,L)),f=pow(1.-max(0.,dot(N,V)),2.2);
      float vein=0.;vec3 q=w*9.;for(int i=0;i<3;i++){vein+=abs(n3(q)-.5);q*=2.1;}vein=smoothstep(.36,.0,vein);float mot=fbm(w*14.)*.25;
      float e1=abs(fract(dot(w,vec3(.31,.94,.12))*150.+fbm(w*4.)*2.)-.5),e2=abs(fract(dot(w,vec3(-.62,.33,.71))*120.)-.5);
      float etch=smoothstep(.07,.0,e1)*clamp(.85-ndl,0.,1.)+smoothstep(.06,.0,e2)*clamp(.45-ndl,0.,1.);float cont=smoothstep(.035,.0,abs(fract(w.y*34.+fbm(w*2.5)*2.)-.5));
      vec3 c=vec3(.80,.80,.78);vec3 col=c*(.07+.42*ndl+mot*.6)*(1.-.35*vein)*(1.-.55*etch)+c*vein*.25+c*cont*.07+c*f*.5+pow(max(0.,dot(reflect(-L,N),V)),40.)*.2;
      gl_FragColor=vec4(col*dm,1.);}` });
    const ball = () => new T.ShaderMaterial({ uniforms: { dil: { value: .32 }, dm: light.ball }, vertexShader: VS, fragmentShader: `uniform float dil,dm;varying vec3 n;varying vec3 v;varying vec3 w;${NOISE}
      void main(){vec3 d=normalize(w);float r=acos(clamp(d.z,-1.,1.))/.6,a=atan(d.y,d.x);
      vec3 scl=vec3(.88,.86,.82)*(.8+.2*n3(d*6.));float vein=smoothstep(.9,1.,n3(vec3(a*6.,r*14.,1.))+n3(vec3(a*20.,r*30.,2.))*.4)*smoothstep(.9,2.4,r);scl=mix(scl,vec3(.45,.1,.12),vein*.75);
      float fib=.5+.5*sin(a*110.+n3(vec3(a*12.,r*20.,3.))*7.);vec3 iris=vec3(.62,.61,.58)*(.35+.65*fib)*(1.-.5*smoothstep(.55,.85,n3(vec3(a*14.,r*9.,4.))));iris=mix(iris*1.5,iris*.3,smoothstep(.25,1.,r));
      vec3 col=mix(iris,scl,smoothstep(.96,1.04,r));col*=1.-.8*smoothstep(.85,1.,r)*(1.-smoothstep(1.,1.1,r));float slit=abs(d.x)/(dil*.6)+abs(d.y)/(dil*1.6);col=mix(vec3(0.),col,smoothstep(.95,1.05,slit));
      vec3 N=normalize(n),V=normalize(v),L=normalize(vec3(.4,.7,.6));gl_FragColor=vec4((col*(.4+.72*max(0.,dot(N,L)))+pow(max(0.,dot(reflect(-L,N),V)),140.)*1.6)*dm,1.);}` });
    const lash = new T.LineBasicMaterial({ color: 0x1a1a19 });
    function eye(r, fine) {
      const e = new T.Group(), b = new T.Mesh(new T.SphereGeometry(r, fine ? 64 : 32, fine ? 44 : 22), ball()); e.add(b);
      const g = new T.SphereGeometry(r * 1.06, fine ? 64 : 28, fine ? 32 : 14, 0, Math.PI * 2, 0, Math.PI * .5), m = skin();
      const up = new T.Mesh(g, m), lo = new T.Mesh(g, m); e.add(up, lo);
      const s = []; for (let i = 0; i < 24; i++) { const a = -1.25 + 2.5 * i / 23, x = Math.sin(a) * r * 1.06, z = Math.cos(a) * r * 1.06; s.push(x, 0, z, x * 1.25, r * .5 * (1 + .3 * Math.sin(i * 7)), z * 1.25 + r * .3); }
      const lg = new T.BufferGeometry(); lg.setAttribute("position", new T.Float32BufferAttribute(s, 3)); up.add(new T.LineSegments(lg, lash));
      return { g: e, b, open: 0, want: 0, speed: 3, blink: -9, off: null, at: new T.Vector3(0, 0, 4),
        set(o) { up.rotation.x = .05 - (Math.PI / 2) * .95 * o; lo.rotation.x = Math.PI - .03 + (Math.PI / 2) * .64 * o; } }; // shut, the lids overlap a little
    }
    const body = new T.Group(); scene.add(body);
    const big = eye(.3, true), small = [], rings = []; body.add(big.g);
    for (let k = 0; k < 2; k++) {
      const ring = new T.Group(), R0 = .55 + k * .2; ring.add(new T.Mesh(new T.TorusGeometry(R0, .025, 14, 160), skin()));
      for (let i = 0; i < 7 + k * 3; i++) { const a = i / (7 + k * 3) * 6.283, e = eye(.075); e.g.position.set(Math.cos(a) * R0, Math.sin(a) * R0, 0); ring.add(e.g); small.push(e); }
      ring.rotation.set(.4 + k * .6, k * .5, 0); body.add(ring); rings.push(ring);
    }
    const all = [big, ...small];
    // the order the small ones wake in: not round the ring, but here, there, as if each heard the one before it
    const order = [9, 3, 14, 0, 11, 6, 16, 2, 8, 13, 5, 10, 1, 15, 4, 12, 7];

    const ptr = { x: 0, y: 0, z: 2.4, on: false, last: -9 }, gaze = new T.Vector3(0, 0, 3), tmp = new T.Vector3();
    let t = 0, ph = 0, was = 0, raf = 0, run = false, turn = .0, turnWant = opt.turn ?? .22, skinWant = 0, skinRate = .5, dil = .32, dilWant = .32, wander = 0, wx = 0, wy = 0, odd = -1, oddTill = 0, W = 0;

    function size() {
      const w = canvas.offsetWidth, px = Math.round(w * Math.min(devicePixelRatio || 1, opt.dpr || 1.75)); // the box, not what a transform makes of it
      if (px && px !== W) { W = px; R.setSize(px, px, false); }
    }
    function frame(dt) {
      t += dt;
      turn += (turnWant - turn) * Math.min(1, dt * 1.2); ph += dt * turn; // the rings sway and carry their eyes round, but never cross the pupil: it always sees you
      rings[0].rotation.set(.42, .7 * Math.sin(ph * 1.3 + .5), ph * .5); rings[1].rotation.set(.76 + .3 * Math.sin(ph * .9 + 1), .5, -ph * .4);
      light.skin.value += clamp(skinWant - light.skin.value, -dt * skinRate, dt * skinRate); dil += (dilWant + Math.sin(t * .7) * .012 - dil) * Math.min(1, dt * 2.5);
      const idle = !ptr.on || t - ptr.last > 6;
      if (idle && t > wander) { wander = t + 1.4 + Math.random() * 3.6; const home = Math.random() < .55; wx = home ? 0 : (Math.random() - .5) * 2.6; wy = home ? 0 : (Math.random() - .5) * 1.4; }
      tmp.set(idle && !ptr.on ? wx : ptr.x + (idle ? wx * .12 : 0), idle && !ptr.on ? wy : ptr.y + (idle ? wy * .12 : 0), ptr.z);
      gaze.lerp(tmp, Math.min(1, dt * 7));
      if (t > oddTill) { oddTill = t + 5 + Math.random() * 9; odd = Math.random() < .6 ? 1 + Math.floor(Math.random() * 17) : -1; } // now and then one of them looks at something else
      for (let i = 0; i < all.length; i++) {
        const e = all[i]; e.open += clamp(e.want - e.open, -dt * 6, dt * e.speed);
        if (e.open > .3 && Math.random() < dt * (i ? .11 : .16)) e.blink = t;
        const bk = Math.max(0, 1 - Math.abs(t - e.blink - .1) / .11); e.set(Math.max(.0, ease(clamp(e.open, 0, 1)) * (1 - bk) + (e.open > 1 ? e.open - 1 : 0)));
        if (i === odd) tmp.set(-gaze.x * 1.5 + 1.2, 1.4, 1.5); else tmp.copy(gaze);
        e.at.lerp(tmp, Math.min(1, dt * (i ? 5 + (i % 5) : 12))); e.g.lookAt(e.at); e.b.material.uniforms.dil.value = dil;
      }
      R.render(scene, cam);
    }
    function loop(now) { if (!run) return; raf = requestAnimationFrame(loop); const dt = Math.min(.05, (now - was) / 1000); was = now; size(); frame(dt); }
    const api = {
      el: canvas,
      start() { if (!run) { run = true; was = performance.now(); raf = requestAnimationFrame(loop); } }, stop() { run = false; cancelAnimationFrame(raf); },
      still(n) { size(); for (let i = 0; i < (n || 60); i++) frame(.05); }, // one finished picture, no loop (reduced motion)
      look(cx, cy) { const r = canvas.getBoundingClientRect(), u = r.height / 2 || 1; ptr.x = clamp((cx - r.left - r.width / 2) / u, -4, 4); ptr.y = clamp(-(cy - r.top - r.height / 2) / u, -4, 4); ptr.on = true; ptr.last = t; },
      forget() { ptr.on = false; },
      big(o, speed) { big.want = o; big.speed = speed || 3; }, others(n, o, speed) { order.forEach((k, i) => { small[k].want = i < n ? (o ?? 1) : 0; small[k].speed = speed || 4; }); },
      skin(v, rate) { skinWant = v; skinRate = rate || .5; }, pupil(v) { dilWant = v; }, turn(v) { turnWant = v; }, blink() { for (const e of all) e.blink = t; },
      awake() { big.open = big.want = 1; for (const e of small) e.open = e.want = 1; light.skin.value = skinWant = 1; },
      debug: { big, small, light, gaze },
    };
    return api;
  };
})();
