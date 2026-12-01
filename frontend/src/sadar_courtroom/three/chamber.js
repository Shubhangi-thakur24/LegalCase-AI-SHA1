// ---------------------------------------------------------------------------
// The chamber. A single-room Indian courtroom built in three.js — dais and bench
// at the far end, bar tables, witness box, the well of the court, and a gallery
// behind. Deliberately low-poly and drawn with hairline edges, so that it reads
// as an architectural plate rather than a game level.
// ---------------------------------------------------------------------------

import * as THREE from 'three'

const C = {
  floor: 0x3a2517,
  floorDark: 0x2b1b12,
  rug: 0x4a2e1c,
  wood: 0x5c3d28,
  woodLight: 0x6b4a31,
  woodDark: 0x2b1b12,
  ink: 0x1a110b,
  paper: 0xf6efe4,
  beige: 0xdfcbb0,
  brass: 0xa98b5b,
  brassDim: 0x7a6140,
  skin: 0xc08a63,
  gown: 0x17110c,
  cool: 0x8fa3b8,
}

const EDGE_COLOR = 0xb99c6f

function standard(color, opts = {}) {
  return new THREE.MeshStandardMaterial({
    color,
    roughness: opts.roughness ?? 0.88,
    metalness: opts.metalness ?? 0.02,
    ...opts,
  })
}

function addEdges(mesh, opacity = 0.16, color = EDGE_COLOR) {
  const geo = new THREE.EdgesGeometry(mesh.geometry, 22)
  const mat = new THREE.LineBasicMaterial({ color, transparent: true, opacity })
  const line = new THREE.LineSegments(geo, mat)
  line.renderOrder = 2
  mesh.add(line)
  return line
}

function box(w, h, d, color, opts = {}) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), standard(color, opts))
  m.castShadow = true
  m.receiveShadow = true
  if (opts.edges !== false) addEdges(m, opts.edgeOpacity ?? 0.14)
  if (opts.x !== undefined) m.position.set(opts.x, opts.y ?? 0, opts.z ?? 0)
  return m
}

function labelTexture(text, { color = '#F6EFE4', size = 46, track = 10, weight = 400, font = 'Georgia, serif' } = {}) {
  const pad = 24
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')
  const f = `${weight} ${size}px ${font}`
  ctx.font = f
  let width = 0
  for (const ch of text) width += ctx.measureText(ch).width + track
  canvas.width = Math.ceil(width + pad * 2)
  canvas.height = size + pad * 2
  const c2 = canvas.getContext('2d')
  c2.clearRect(0, 0, canvas.width, canvas.height)
  c2.font = f
  c2.fillStyle = color
  c2.textBaseline = 'middle'
  let x = pad
  for (const ch of text) {
    c2.fillText(ch, x, canvas.height / 2)
    x += c2.measureText(ch).width + track
  }
  const tex = new THREE.CanvasTexture(canvas)
  tex.anisotropy = 4
  return { texture: tex, aspect: canvas.width / canvas.height }
}

function emblemTexture() {
  const s = 512
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = s
  const g = canvas.getContext('2d')
  g.clearRect(0, 0, s, s)
  g.strokeStyle = 'rgba(185,156,111,0.55)'
  g.lineWidth = 2
  // outer ring
  g.beginPath()
  g.arc(s / 2, s / 2, s * 0.44, 0, Math.PI * 2)
  g.stroke()
  g.beginPath()
  g.arc(s / 2, s / 2, s * 0.40, 0, Math.PI * 2)
  g.strokeStyle = 'rgba(185,156,111,0.22)'
  g.lineWidth = 1
  g.stroke()

  // beam and scales, drawn as hairlines
  g.strokeStyle = 'rgba(246,239,228,0.72)'
  g.lineWidth = 2.5
  g.beginPath()
  g.moveTo(s * 0.28, s * 0.36)
  g.lineTo(s * 0.72, s * 0.36)
  g.stroke()
  g.beginPath()
  g.moveTo(s * 0.5, s * 0.24)
  g.lineTo(s * 0.5, s * 0.66)
  g.stroke()
  g.beginPath()
  g.arc(s * 0.5, s * 0.24, 8, 0, Math.PI * 2)
  g.stroke()

  const pan = (x) => {
    g.beginPath()
    g.moveTo(x, s * 0.36)
    g.lineTo(x - s * 0.075, s * 0.5)
    g.lineTo(x + s * 0.075, s * 0.5)
    g.closePath()
    g.stroke()
  }
  pan(s * 0.31)
  pan(s * 0.69)
  g.beginPath()
  g.moveTo(s * 0.4, s * 0.66)
  g.lineTo(s * 0.6, s * 0.66)
  g.stroke()
  const tex = new THREE.CanvasTexture(canvas)
  return tex
}

export class Chamber {
  constructor(canvas, opts = {}) {
    this.canvas = canvas
    this.opts = opts
    this.disposed = false
    this.input = { forward: false, back: false, left: false, right: false }
    this.speaker = null
    this.clock = new THREE.Clock()
    this.yaw = 0
    this.velocity = new THREE.Vector3()
    this.rings = {}
    this.time = 0

    this.scene = new THREE.Scene()
    this.scene.background = new THREE.Color(C.floorDark)
    this.scene.fog = new THREE.Fog(C.floorDark, 26, 46)

    this.camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200)

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: 'high-performance',
    })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.14

    this.cam = {
      target: new THREE.Vector3(0, 1.8, -4),
      theta: 0,
      phi: 1.26,
      radius: 17,
    }
    this.camGoal = { ...this.cam, target: this.cam.target.clone() }

    this.buildLights()
    this.buildRoom()
    this.buildBench()
    this.buildBar()
    this.buildWitnessBox()
    this.buildGallery()
    this.buildAdvocate()

    this.setShot('establish')
    this.attachControls()
    this.resize()

    this.loop = this.loop.bind(this)
    this.raf = requestAnimationFrame(this.loop)
    this.ready = true
  }

  /* --------------------------------------------------------------- lights */

  buildLights() {
    const hemi = new THREE.HemisphereLight(0xf6efe4, 0x3a2517, 1.05)
    this.scene.add(hemi)

    const key = new THREE.DirectionalLight(0xffd9a8, 2.4)
    key.position.set(5.5, 13, 7)
    key.castShadow = true
    key.shadow.mapSize.set(1024, 1024)
    key.shadow.camera.left = -14
    key.shadow.camera.right = 14
    key.shadow.camera.top = 14
    key.shadow.camera.bottom = -14
    key.shadow.camera.far = 40
    key.shadow.bias = -0.0016
    this.scene.add(key)
    this.key = key

    const warm = new THREE.PointLight(0xffb870, 55, 22, 2)
    warm.position.set(0, 6.2, -6.5)
    this.scene.add(warm)

    const warm2 = new THREE.PointLight(0xffc78f, 34, 24, 2)
    warm2.position.set(0, 6.6, 4)
    this.scene.add(warm2)

    const fill = new THREE.DirectionalLight(C.cool, 0.5)
    fill.position.set(-8, 6, -10)
    this.scene.add(fill)
  }

  /* ----------------------------------------------------------------- room */

  buildRoom() {
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(24, 26), standard(C.floor, { roughness: 0.95 }))
    floor.rotation.x = -Math.PI / 2
    floor.position.z = -1
    floor.receiveShadow = true
    this.scene.add(floor)

    // the well of the court — a hairline plate, drawn rather than textured
    const rug = new THREE.Mesh(new THREE.PlaneGeometry(9.4, 7.4), standard(C.rug, { roughness: 0.98 }))
    rug.rotation.x = -Math.PI / 2
    rug.position.set(0, 0.008, -3.4)
    rug.receiveShadow = true
    this.scene.add(rug)
    addEdges(rug, 0.1)

    // hairline court markings
    const markMat = new THREE.LineBasicMaterial({ color: EDGE_COLOR, transparent: true, opacity: 0.2 })
    const marks = [
      [-4.9, -7.5, 4.9, -7.5],
      [-4.9, 0.4, 4.9, 0.4],
      [-4.9, -7.5, -4.9, 0.4],
      [4.9, -7.5, 4.9, 0.4],
    ]
    const pts = []
    marks.forEach(([x1, z1, x2, z2]) => {
      pts.push(new THREE.Vector3(x1, 0.014, z1), new THREE.Vector3(x2, 0.014, z2))
    })
    const g = new THREE.BufferGeometry().setFromPoints(pts)
    this.scene.add(new THREE.LineSegments(g, markMat))

    // walls
    const wallMat = standard(C.woodDark, { roughness: 0.95 })
    const back = new THREE.Mesh(new THREE.PlaneGeometry(24, 9.2), wallMat)
    back.position.set(0, 4.6, -11.2)
    back.receiveShadow = true
    this.scene.add(back)

    const sideL = new THREE.Mesh(new THREE.PlaneGeometry(26, 9.2), wallMat)
    sideL.rotation.y = Math.PI / 2
    sideL.position.set(-12, 4.6, 0)
    sideL.receiveShadow = true
    this.scene.add(sideL)

    const sideR = sideL.clone()
    sideR.rotation.y = -Math.PI / 2
    sideR.position.x = 12
    this.scene.add(sideR)

    const front = new THREE.Mesh(new THREE.PlaneGeometry(24, 9.2), wallMat)
    front.rotation.y = Math.PI
    front.position.set(0, 4.6, 11.2)
    this.scene.add(front)

    const ceiling = new THREE.Mesh(
      new THREE.PlaneGeometry(24, 26),
      new THREE.MeshBasicMaterial({ color: 0x150d08, fog: false }),
    )
    ceiling.rotation.x = Math.PI / 2
    ceiling.position.set(0, 9.1, -1)
    this.scene.add(ceiling)

    // pilasters and wainscot on the back wall
    for (let i = -2; i <= 2; i++) {
      const p = box(0.5, 9.2, 0.45, C.wood, { x: i * 4.4, y: 4.6, z: -11 })
      this.scene.add(p)
      const cap = box(0.78, 0.22, 0.6, C.brassDim, { x: i * 4.4, y: 8.9, z: -11, edgeOpacity: 0.3 })
      this.scene.add(cap)
      const base = box(0.78, 0.34, 0.6, C.woodDark, { x: i * 4.4, y: 0.17, z: -11 })
      this.scene.add(base)
    }

    // dado rail
    const dado = box(24, 0.1, 0.16, C.brassDim, { x: 0, y: 1.5, z: -11.08, edgeOpacity: 0.3 })
    this.scene.add(dado)

    // lamp pendants
    const pend = [
      [0, -6.5],
      [-5.5, -1],
      [5.5, -1],
      [0, 4.5],
    ]
    pend.forEach(([x, z]) => {
      const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 2.2, 4), standard(C.brassDim))
      cord.position.set(x, 7.9, z)
      this.scene.add(cord)
      const shade = new THREE.Mesh(
        new THREE.ConeGeometry(0.42, 0.34, 16, 1, true),
        standard(C.brass, { metalness: 0.4, roughness: 0.5, side: THREE.DoubleSide }),
      )
      shade.position.set(x, 6.7, z)
      shade.rotation.x = Math.PI
      this.scene.add(shade)
      const bulb = new THREE.Mesh(
        new THREE.SphereGeometry(0.11, 12, 12),
        new THREE.MeshBasicMaterial({ color: 0xffe4b8 }),
      )
      bulb.position.set(x, 6.62, z)
      this.scene.add(bulb)
    })

    // columns flanking the well
    const colGeo = new THREE.CylinderGeometry(0.36, 0.44, 9, 18)
    ;[
      [-9.6, -7],
      [9.6, -7],
      [-9.6, 1.5],
      [9.6, 1.5],
    ].forEach(([x, z]) => {
      const col = new THREE.Mesh(colGeo, standard(C.wood, { roughness: 0.9 }))
      col.position.set(x, 4.5, z)
      col.castShadow = true
      this.scene.add(col)
      addEdges(col, 0.12)
      const cap = box(1.0, 0.26, 1.0, C.brassDim, { x, y: 8.85, z })
      this.scene.add(cap)
      const base = box(1.0, 0.3, 1.0, C.woodDark, { x, y: 0.15, z })
      this.scene.add(base)
    })
  }

  /* ---------------------------------------------------------------- bench */

  buildBench() {
    const dais = box(12, 0.62, 3.6, C.woodDark, { x: 0, y: 0.31, z: -8.4, edgeOpacity: 0.2 })
    this.scene.add(dais)

    const desk = box(10.6, 1.12, 1.6, C.wood, { x: 0, y: 1.17, z: -7.9 })
    this.scene.add(desk)

    const top = box(11.0, 0.1, 1.86, C.brassDim, { x: 0, y: 1.78, z: -7.9, edgeOpacity: 0.24 })
    this.scene.add(top)

    const lip = box(11.0, 0.24, 0.14, C.woodLight, { x: 0, y: 1.94, z: -7.0, edgeOpacity: 0.2 })
    this.scene.add(lip)

    // backdrop panel and emblem
    const panel = box(10.2, 4.1, 0.28, C.ink, { x: 0, y: 3.6, z: -10.5, edgeOpacity: 0.2 })
    this.scene.add(panel)

    const emblem = new THREE.Mesh(
      new THREE.PlaneGeometry(2.5, 2.5),
      new THREE.MeshBasicMaterial({ map: emblemTexture(), transparent: true, opacity: 0.9 }),
    )
    emblem.position.set(0, 4.1, -10.34)
    this.scene.add(emblem)

    // the Judge
    this.judge = this.makeFigure({ gown: C.gown, skin: C.skin, seatedGlow: false })
    this.judge.position.set(0, 0.62, -9.1)
    this.judge.scale.setScalar(1.06)
    this.scene.add(this.judge)

    // gavel block, papers, a small lamp on the bench
    const papers = box(0.5, 0.03, 0.34, C.paper, { x: 2.6, y: 1.85, z: -7.8, edgeOpacity: 0.1 })
    this.scene.add(papers)
    const papers2 = box(0.46, 0.025, 0.3, C.paper, { x: 2.58, y: 1.88, z: -7.78, edgeOpacity: 0.1 })
    papers2.rotation.y = 0.16
    this.scene.add(papers2)

    const block = box(0.3, 0.08, 0.3, C.woodDark, { x: -2.4, y: 1.87, z: -7.7 })
    this.scene.add(block)
    const gavel = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.24, 10), standard(C.woodDark))
    gavel.rotation.z = Math.PI / 2
    gavel.position.set(-2.4, 1.94, -7.7)
    gavel.castShadow = true
    this.scene.add(gavel)
    this.gavel = gavel

    // clerk / reader
    this.clerk = this.makeFigure({ gown: 0x22303c, skin: 0xb9825d })
    this.clerk.position.set(7.4, 0, -8.6)
    this.clerk.rotation.y = -0.4
    this.clerk.scale.setScalar(0.94)
    this.scene.add(this.clerk)

    this.addLabel('THE BENCH', 0, 3.16, -9.7, { color: '#F6EFE4', scale: 2.1 })
  }

  /* ------------------------------------------------------------------ bar */

  buildBar() {
    const makeTable = (x) => {
      const g = new THREE.Group()
      const top = box(3.6, 0.12, 1.6, C.wood, { y: 0.78 })
      g.add(top)
      const apron = box(3.4, 0.34, 1.4, C.woodDark, { y: 0.56 })
      g.add(apron)
      ;[
        [-1.6, -0.65],
        [1.6, -0.65],
        [-1.6, 0.65],
        [1.6, 0.65],
      ].forEach(([dx, dz]) => {
        const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.72, 8), standard(C.woodDark))
        leg.position.set(dx, 0.36, dz)
        leg.castShadow = true
        g.add(leg)
      })
      g.position.set(x, 0, -1.6)
      this.scene.add(g)
      // counsel bundles
      const b1 = box(0.36, 0.16, 0.28, 0x6d2b1f, { x: x - 0.9, y: 0.92, z: -1.9, edgeOpacity: 0.12 })
      const b2 = box(0.34, 0.1, 0.26, 0x2f3b46, { x: x + 0.7, y: 0.89, z: -1.3, edgeOpacity: 0.12 })
      b2.rotation.y = -0.2
      this.scene.add(b1, b2)
      return g
    }
    makeTable(-4.7)
    makeTable(4.7)

    this.petitionerFigure = this.makeFigure({ gown: C.gown, skin: 0xbb8259 })
    this.petitionerFigure.position.set(-4.7, 0, -2.6)
    this.scene.add(this.petitionerFigure)

    this.respondentFigure = this.makeFigure({ gown: C.gown, skin: 0xc08a63 })
    this.respondentFigure.position.set(4.7, 0, -2.6)
    this.respondentFigure.rotation.y = -0.06
    this.scene.add(this.respondentFigure)

    this.addLabel('PETITIONER', -4.7, 2.02, -2.9, { scale: 1.6, color: '#DFCBB0' })
    this.addLabel('RESPONDENT', 4.7, 2.02, -2.9, { scale: 1.6, color: '#DFCBB0' })

    // the rostrum where the advocate stands
    const pod = new THREE.Group()
    const base = box(1.0, 0.98, 0.62, C.wood, { y: 0.49 })
    pod.add(base)
    const deskTop = box(1.18, 0.08, 0.78, C.brassDim, { y: 1.02, edgeOpacity: 0.3 })
    deskTop.rotation.x = -0.13
    deskTop.position.z = 0.03
    pod.add(deskTop)
    const foot = box(1.1, 0.06, 0.7, C.woodDark, { y: 0.03 })
    pod.add(foot)
    pod.position.set(0, 0, -4.6)
    this.scene.add(pod)
    this.podium = pod

    // a single chair beside the rostrum
    const chair = new THREE.Group()
    const seat = box(0.52, 0.08, 0.5, C.woodDark, { y: 0.46 })
    const backr = box(0.52, 0.6, 0.07, C.woodDark, { y: 0.78, z: -0.22 })
    chair.add(seat, backr)
    chair.position.set(-2.1, 0, -3.4)
    chair.rotation.y = 0.5
    this.scene.add(chair)
  }

  buildWitnessBox() {
    const g = new THREE.Group()
    const base = box(2.0, 1.0, 1.7, C.wood, { y: 0.5 })
    g.add(base)
    const rail = box(2.1, 0.09, 1.8, C.brassDim, { y: 1.02, edgeOpacity: 0.28 })
    g.add(rail)
    // hairline balustrade at the front
    for (let i = 0; i < 5; i++) {
      const bal = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.34, 6), standard(C.brassDim))
      bal.position.set(-0.8 + i * 0.4, 1.2, 0.86)
      g.add(bal)
    }
    const handRail = box(2.0, 0.05, 0.08, C.brass, { y: 1.38, z: 0.86, edgeOpacity: 0.3 })
    g.add(handRail)
    g.position.set(7.2, 0, -5.0)
    this.scene.add(g)

    this.witnessFigure = this.makeFigure({ gown: 0x3b2f26, skin: 0xa9764f })
    this.witnessFigure.position.set(7.2, 1.02, -5.1)
    this.witnessFigure.scale.setScalar(0.96)
    this.witnessFigure.rotation.y = -0.5
    this.scene.add(this.witnessFigure)

    this.addLabel('WITNESS', 6.85, 2.12, -5.0, { scale: 1.35, color: '#DFCBB0' })
  }

  buildGallery() {
    for (let row = 0; row < 4; row++) {
      const z = 3.2 + row * 1.7
      const bench = box(13, 0.44, 0.9, C.woodDark, { x: 0, y: 0.44, z, edgeOpacity: 0.12 })
      this.scene.add(bench)
      const back = box(13, 0.62, 0.12, C.wood, { x: 0, y: 0.78, z: z + 0.42, edgeOpacity: 0.14 })
      this.scene.add(back)
      // a couple of seated silhouettes so the room is not empty
      for (let i = 0; i < 5; i++) {
        if ((row + i) % 3 === 0) continue
        const p = this.makeFigure({ gown: 0x2e2620, skin: 0xa3764f, seated: true })
        p.position.set(-5.4 + i * 2.6, 0.44, z - 0.05)
        p.scale.setScalar(0.9)
        this.scene.add(p)
      }
    }
    // door at the back
    const door = box(2.4, 3.6, 0.18, C.ink, { x: 0, y: 1.8, z: 11.05, edgeOpacity: 0.25 })
    this.scene.add(door)
    const arch = box(2.8, 0.12, 0.24, C.brassDim, { x: 0, y: 3.66, z: 11.0 })
    this.scene.add(arch)

    this.addLabel('GALLERY', 0, 3.1, 7.4, { scale: 2.0, color: '#7a6140' })
  }

  /* -------------------------------------------------------------- figures */

  makeFigure({ gown = C.gown, skin = C.skin, seated = false } = {}) {
    const g = new THREE.Group()
    const scale = seated ? 0.72 : 1
    const bodyH = seated ? 0.62 : 0.95

    const skirt = new THREE.Mesh(
      new THREE.CylinderGeometry(0.28, 0.42, 0.62 * scale + 0.12, 14),
      standard(gown, { roughness: 0.95 }),
    )
    skirt.position.y = 0.36
    skirt.castShadow = true
    g.add(skirt)

    const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.235, 0.3, bodyH, 14), standard(gown, { roughness: 0.95 }))
    torso.position.y = 0.68 + bodyH / 2 - 0.2
    torso.castShadow = true
    g.add(torso)

    // advocate's bands
    const collar = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.1, 0.035), standard(C.paper, { roughness: 0.6 }))
    collar.position.set(0, 0.68 + bodyH - 0.16, 0.21)
    g.add(collar)
    const band = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.2, 0.03), standard(C.paper, { roughness: 0.6 }))
    band.position.set(0, 0.68 + bodyH - 0.32, 0.235)
    g.add(band)

    const head = new THREE.Mesh(new THREE.SphereGeometry(0.165, 18, 16), standard(skin, { roughness: 0.72 }))
    head.position.y = 0.68 + bodyH + 0.14
    head.castShadow = true
    g.add(head)

    const hair = new THREE.Mesh(
      new THREE.SphereGeometry(0.172, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55),
      standard(0x1b1310, { roughness: 0.95 }),
    )
    hair.position.y = 0.68 + bodyH + 0.155
    g.add(hair)

    const armGeo = new THREE.CylinderGeometry(0.05, 0.045, 0.6, 8)
    const mkArm = (x) => {
      const a = new THREE.Mesh(armGeo, standard(gown, { roughness: 0.95 }))
      a.position.set(x, 0.68 + bodyH * 0.55, 0.02)
      a.rotation.z = x > 0 ? -0.12 : 0.12
      a.castShadow = true
      g.add(a)
      return a
    }
    mkArm(0.28)
    mkArm(-0.28)

    if (!seated) {
      // a slim folder of papers, held low
      const folder = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.02, 0.34), standard(0xe8dcc6, { roughness: 0.7 }))
      folder.position.set(-0.28, 0.95, 0.14)
      folder.rotation.set(0.2, 0.3, 0.2)
      g.add(folder)
    }
    g.userData.baseY = 0
    return g
  }

  buildAdvocate() {
    this.advocate = this.makeFigure({ gown: 0x1c1510, skin: 0xc9946d })
    this.advocate.position.set(0, 0, -5.85)
    this.advocate.traverse((o) => {
      if (o.isMesh) o.castShadow = true
    })
    this.scene.add(this.advocate)

    // a subtle ring under the counsel who is on their feet
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xd9b982,
      transparent: true,
      opacity: 0,
      side: THREE.DoubleSide,
    })
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.55, 0.6, 48), ringMat)
    ring.rotation.x = -Math.PI / 2
    ring.position.set(0, 0.02, -5.85)
    this.scene.add(ring)
    this.rings.advocate = ring
    this.rings.bench = this.makeRing(0, -7.0)
    this.rings.opposing = this.makeRing(4.7, -2.6)
    this.rings.witness = this.makeRing(7.2, -4.2)
    this.rings.user = this.rings.advocate

    this.addLabel('THE BAR', 2.85, 1.62, -4.7, { scale: 1.15, color: '#a98b5b' })
  }

  makeRing(x, z) {
    const mat = new THREE.MeshBasicMaterial({ color: 0xd9b982, transparent: true, opacity: 0, side: THREE.DoubleSide })
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.62, 0.67, 48), mat)
    ring.rotation.x = -Math.PI / 2
    ring.position.set(x, 0.022, z)
    this.scene.add(ring)
    return ring
  }

  addLabel(text, x, y, z, { scale = 1.6, color = '#F6EFE4' } = {}) {
    const { texture, aspect } = labelTexture(text, { color, size: 44, track: 9 })
    const mat = new THREE.SpriteMaterial({ map: texture, transparent: true, opacity: 0.46, depthWrite: false })
    const sprite = new THREE.Sprite(mat)
    sprite.position.set(x, y, z)
    sprite.scale.set(scale, scale / aspect, 1)
    this.scene.add(sprite)
    return sprite
  }

  /* -------------------------------------------------------------- controls */

  attachControls() {
    const el = this.canvas
    let dragging = false
    let px = 0
    let py = 0

    this.onPointerDown = (e) => {
      dragging = true
      px = e.clientX
      py = e.clientY
      el.setPointerCapture?.(e.pointerId)
      el.style.cursor = 'grabbing'
    }
    this.onPointerMove = (e) => {
      if (!dragging) return
      const dx = (e.clientX - px) / el.clientWidth
      const dy = (e.clientY - py) / el.clientHeight
      px = e.clientX
      py = e.clientY
      this.camGoal.theta -= dx * 2.4
      this.camGoal.phi = Math.max(0.22, Math.min(1.48, this.camGoal.phi - dy * 1.6))
    }
    this.onPointerUp = () => {
      dragging = false
      el.style.cursor = 'grab'
    }
    this.onWheel = (e) => {
      e.preventDefault()
      this.camGoal.radius = Math.max(4.5, Math.min(24, this.camGoal.radius + e.deltaY * 0.012))
    }
    el.addEventListener('pointerdown', this.onPointerDown)
    el.addEventListener('pointermove', this.onPointerMove)
    el.addEventListener('pointerup', this.onPointerUp)
    el.addEventListener('pointerleave', this.onPointerUp)
    el.addEventListener('wheel', this.onWheel, { passive: false })
    el.style.cursor = 'grab'
  }

  setShot(name) {
    const shots = {
      establish: { target: [0, 1.7, -4.9], theta: 0, phi: 1.27, radius: 15.0 },
      bench: { target: [0, 2.0, -8.2], theta: 0.03, phi: 1.43, radius: 7.4 },
      advocate: { target: [0, 1.72, -6.3], theta: 0.3, phi: 1.35, radius: 7.8 },
      reverse: { target: [0, 1.28, -4.2], theta: Math.PI, phi: 1.39, radius: 5.6 },
      plan: { target: [0, 0.5, -3.4], theta: 0.001, phi: 0.3, radius: 14.0 },
      side: { target: [0, 1.6, -4.6], theta: 1.16, phi: 1.31, radius: 11.0 },
    }
    const s = shots[name] || shots.establish
    this.shotName = name
    this.camGoal.target = new THREE.Vector3(...s.target)
    this.camGoal.theta = s.theta
    this.camGoal.phi = s.phi
    this.camGoal.radius = s.radius
  }

  setInput(patch) {
    Object.assign(this.input, patch)
  }

  setSpeaker(id) {
    this.speaker = id
  }

  /* ------------------------------------------------------------------ loop */

  updateAdvocate(dt) {
    const dir = new THREE.Vector3()
    if (this.input.forward) dir.z -= 1
    if (this.input.back) dir.z += 1
    if (this.input.left) dir.x -= 1
    if (this.input.right) dir.x += 1

    const moving = dir.lengthSq() > 0
    if (moving) {
      dir.normalize()
      const speed = 3.1
      this.velocity.lerp(dir.multiplyScalar(speed), 1 - Math.pow(0.0009, dt))
    } else {
      this.velocity.lerp(new THREE.Vector3(), 1 - Math.pow(0.0005, dt))
    }

    const p = this.advocate.position
    p.addScaledVector(this.velocity, dt)

    // chamber bounds — the well of the court and the bar, nothing beyond
    const bounds = { minX: -7.4, maxX: 7.4, minZ: -6.6, maxZ: 1.9 }

    // keep clear of the two bar tables and the rostrum face
    const obstacles = [
      { x: -4.7, z: -1.6, hx: 2.0, hz: 1.0 },
      { x: 4.7, z: -1.6, hx: 2.0, hz: 1.0 },
      { x: 0, z: -4.6, hx: 0.75, hz: 0.55 },
      { x: 7.2, z: -5.0, hx: 1.15, hz: 1.0 },
    ]
    for (const o of obstacles) {
      const dx = p.x - o.x
      const dz = p.z - o.z
      const px = o.hx + 0.42 - Math.abs(dx)
      const pz = o.hz + 0.42 - Math.abs(dz)
      if (px > 0 && pz > 0) {
        if (px < pz) p.x += Math.sign(dx || 1) * px
        else p.z += Math.sign(dz || 1) * pz
      }
    }

    p.x = Math.max(bounds.minX, Math.min(bounds.maxX, p.x))
    p.z = Math.max(bounds.minZ, Math.min(bounds.maxZ, p.z))

    // face the direction of travel
    if (moving && this.velocity.lengthSq() > 0.05) {
      const targetYaw = Math.atan2(this.velocity.x, this.velocity.z)
      let d = targetYaw - this.yaw
      while (d > Math.PI) d -= Math.PI * 2
      while (d < -Math.PI) d += Math.PI * 2
      this.yaw += d * Math.min(1, dt * 9)
    }
    this.advocate.rotation.y = this.yaw

    // idle breathing and a walking bob
    const speed = this.velocity.length()
    const bob = Math.sin(this.time * (speed > 0.4 ? 11 : 1.6)) * (speed > 0.4 ? 0.022 : 0.006)
    this.advocate.position.y = bob

    if (this.rings.advocate) {
      this.rings.advocate.position.x = p.x
      this.rings.advocate.position.z = p.z
    }
  }

  updateCamera(dt) {
    const k = 1 - Math.pow(0.001, dt)
    this.cam.theta += (this.camGoal.theta - this.cam.theta) * k
    this.cam.phi += (this.camGoal.phi - this.cam.phi) * k
    this.cam.radius += (this.camGoal.radius - this.cam.radius) * k
    this.cam.target.lerp(this.camGoal.target, k)

    const { theta, phi, radius, target } = this.cam
    const pos = new THREE.Vector3(
      target.x + radius * Math.sin(phi) * Math.sin(theta),
      target.y + radius * Math.cos(phi),
      target.z + radius * Math.sin(phi) * Math.cos(theta),
    )
    this.camera.position.copy(pos)
    this.camera.lookAt(target)
  }

  loop() {
    if (this.disposed) return
    const dt = Math.min(this.clock.getDelta(), 0.05)
    this.time += dt

    this.updateAdvocate(dt)
    this.updateCamera(dt)

    // speaker rings breathe
    Object.entries(this.rings).forEach(([key, ring]) => {
      const active = this.speaker === key || (this.speaker === 'user' && key === 'advocate')
      const goal = active ? 0.42 + Math.sin(this.time * 3.4) * 0.12 : 0
      ring.material.opacity += (goal - ring.material.opacity) * Math.min(1, dt * 6)
      const s = 1 + (active ? Math.sin(this.time * 3.4) * 0.02 : 0)
      ring.scale.setScalar(s)
    })

    // the Bench is never entirely still
    if (this.judge) this.judge.rotation.y = Math.sin(this.time * 0.42) * 0.05
    if (this.witnessFigure) this.witnessFigure.rotation.y = -0.5 + Math.sin(this.time * 0.7) * 0.03

    this.renderer.render(this.scene, this.camera)
    this.raf = requestAnimationFrame(this.loop)
  }

  resize() {
    const parent = this.canvas.parentElement
    if (!parent) return
    const w = parent.clientWidth || 1
    const h = parent.clientHeight || 1
    this.renderer.setSize(w, h, false)
    this.camera.aspect = w / h
    this.camera.updateProjectionMatrix()
  }

  dispose() {
    this.disposed = true
    cancelAnimationFrame(this.raf)
    const el = this.canvas
    el.removeEventListener('pointerdown', this.onPointerDown)
    el.removeEventListener('pointermove', this.onPointerMove)
    el.removeEventListener('pointerup', this.onPointerUp)
    el.removeEventListener('pointerleave', this.onPointerUp)
    el.removeEventListener('wheel', this.onWheel)
    this.scene.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose()
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material]
        mats.forEach((m) => {
          if (m.map) m.map.dispose()
          m.dispose()
        })
      }
    })
    this.renderer.dispose()
  }
}
