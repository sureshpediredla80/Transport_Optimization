import React, { useEffect, useRef, useState } from 'react'

const DEFAULTS = { blur: 18, opacity: 0.62, refract: 6 }

export default function LandingPage({ onEnterDashboard }) {
  const canvasRef = useRef(null)
  const [blur, setBlur] = useState(DEFAULTS.blur)
  const [opacity, setOpacity] = useState(DEFAULTS.opacity)
  const [refract, setRefract] = useState(DEFAULTS.refract)

  // Sync CSS variables & inline SVG feDisplacementMap scale
  useEffect(() => {
    const root = document.documentElement
    root.style.setProperty('--glass-blur', `${blur}px`)
    root.style.setProperty('--glass-opacity', String(opacity))
    root.style.setProperty('--refract-scale', String(refract))
    const disp = document.getElementById('liquid-refract-map')
    if (disp) {
      disp.setAttribute('scale', String(refract))
    }
  }, [blur, opacity, refract])

  // Cursor-tracking radial white specular sheen
  useEffect(() => {
    const onMove = e => {
      const panels = document.querySelectorAll('.landing-glass')
      panels.forEach(panel => {
        const rect = panel.getBoundingClientRect()
        panel.style.setProperty('--mouse-x', `${e.clientX - rect.left}px`)
        panel.style.setProperty('--mouse-y', `${e.clientY - rect.top}px`)
      })
    }
    window.addEventListener('mousemove', onMove, { passive: true })
    return () => window.removeEventListener('mousemove', onMove)
  }, [])

  // 3D Isometric Animated Smart City Transit Engine
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')

    let width = window.innerWidth
    let height = window.innerHeight
    let dpr = Math.min(window.devicePixelRatio || 1, 2)
    let targetYaw = 0
    let yaw = 0
    let baseOrbitYaw = 0
    let targetOffsetX = 0
    let targetOffsetY = 0
    let offsetX = 0
    let offsetY = 0
    let isDragging = false
    let dragStartX = 0
    let dragStartY = 0
    let dragYawStart = 0
    let animId = null

    const onPointerDown = e => {
      isDragging = true
      dragStartX = e.clientX
      dragStartY = e.clientY
      dragYawStart = targetYaw
    }

    const onPointerMove = e => {
      if (isDragging) {
        const dx = e.clientX - dragStartX
        const dy = e.clientY - dragStartY
        targetYaw = Math.max(-0.55, Math.min(0.55, dragYawStart + dx * 0.0022))
        targetOffsetY = Math.max(-44, Math.min(44, dy * 0.25))
      } else {
        const nx = (e.clientX / width - 0.5) * 2
        const ny = (e.clientY / height - 0.5) * 2
        targetOffsetX = nx * 16
        targetOffsetY = ny * 10
        targetYaw = nx * 0.045
      }
    }

    const onPointerUp = () => {
      isDragging = false
    }

    const resize = () => {
      width = window.innerWidth
      height = window.innerHeight
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.floor(width * dpr)
      canvas.height = Math.floor(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
    }

    canvas.addEventListener('pointerdown', onPointerDown)
    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)
    window.addEventListener('resize', resize)
    resize()

    function getScale() {
      return Math.min(width / 16.5, height / 11.2, 68)
    }

    function iso(gx, gy, gz = 0, driftZ = 0) {
      const s = getScale()
      const totalYaw = yaw + baseOrbitYaw
      const cosY = Math.cos(totalYaw)
      const sinY = Math.sin(totalYaw)
      const rx = gx * cosY - gy * sinY
      const ry = gx * sinY + gy * cosY

      const cx = width * 0.5 + offsetX
      const cy = height * 0.52 + offsetY + driftZ

      return {
        x: cx + (rx - ry) * s * 0.88,
        y: cy + (rx + ry) * s * 0.44 - gz * s * 0.92,
      }
    }

    function drawOrientedBox(cx, cy, zBase, length, widthBox, heightBox, angle, opts = {}) {
      const {
        top = 'rgba(255, 255, 255, 0.98)',
        sideA = 'rgba(226, 232, 240, 0.92)',
        sideB = 'rgba(241, 245, 249, 0.95)',
        front = 'rgba(15, 23, 42, 0.88)',
        back = 'rgba(51, 65, 85, 0.85)',
        stroke = 'rgba(255, 255, 255, 0.9)',
        edgeStroke = 'rgba(15, 23, 42, 0.14)',
      } = opts

      const cosA = Math.cos(angle)
      const sinA = Math.sin(angle)
      const hl = length * 0.5
      const hw = widthBox * 0.5

      const corner = (lx, ly, lz) =>
        iso(cx + lx * cosA - ly * sinA, cy + lx * sinA + ly * cosA, zBase + lz)

      const b0 = corner(-hl, -hw, 0)
      const b1 = corner(hl, -hw, 0)
      const b2 = corner(hl, hw, 0)
      const b3 = corner(-hl, hw, 0)

      const t0 = corner(-hl, -hw, heightBox)
      const t1 = corner(hl, -hw, heightBox)
      const t2 = corner(hl, hw, heightBox)
      const t3 = corner(-hl, hw, heightBox)

      const faces = [
        { pts: [b0, b1, t1, t0], fill: sideA, depth: (b0.y + b1.y) * 0.5 },
        { pts: [b2, b3, t3, t2], fill: sideB, depth: (b2.y + b3.y) * 0.5 },
        { pts: [b1, b2, t2, t1], fill: front, depth: (b1.y + b2.y) * 0.5 },
        { pts: [b3, b0, t0, t3], fill: back, depth: (b3.y + b0.y) * 0.5 },
      ]

      faces.sort((a, b) => a.depth - b.depth)
      faces.forEach(f => {
        ctx.beginPath()
        ctx.moveTo(f.pts[0].x, f.pts[0].y)
        ctx.lineTo(f.pts[1].x, f.pts[1].y)
        ctx.lineTo(f.pts[2].x, f.pts[2].y)
        ctx.lineTo(f.pts[3].x, f.pts[3].y)
        ctx.closePath()
        ctx.fillStyle = f.fill
        ctx.fill()
        ctx.strokeStyle = edgeStroke
        ctx.lineWidth = 0.7
        ctx.stroke()
      })

      ctx.beginPath()
      ctx.moveTo(t0.x, t0.y)
      ctx.lineTo(t1.x, t1.y)
      ctx.lineTo(t2.x, t2.y)
      ctx.lineTo(t3.x, t3.y)
      ctx.closePath()
      ctx.fillStyle = top
      ctx.fill()
      ctx.strokeStyle = stroke
      ctx.lineWidth = 0.85
      ctx.stroke()
    }

    function drawIsoBox(cx, cy, length, widthBox, heightBox, zBase, opts = {}) {
      drawOrientedBox(cx, cy, zBase, length, widthBox, heightBox, 0, {
        top: opts.top || 'rgba(255, 255, 255, 0.98)',
        sideA: opts.left || opts.sideA || 'rgba(226, 232, 240, 0.92)',
        sideB: opts.right || opts.sideB || 'rgba(241, 245, 249, 0.95)',
        front: opts.right || opts.front || 'rgba(241, 245, 249, 0.95)',
        back: opts.left || opts.back || 'rgba(226, 232, 240, 0.92)',
        stroke: opts.stroke || 'rgba(255, 255, 255, 0.9)',
        edgeStroke: opts.edgeStroke || 'rgba(15, 23, 42, 0.08)',
      })
    }

    function drawIsoRect(cx, cy, length, widthBox, z, fill, stroke, lineWidth = 1) {
      const hl = length * 0.5
      const hw = widthBox * 0.5
      const p0 = iso(cx - hl, cy - hw, z)
      const p1 = iso(cx + hl, cy - hw, z)
      const p2 = iso(cx + hl, cy + hw, z)
      const p3 = iso(cx - hl, cy + hw, z)

      ctx.beginPath()
      ctx.moveTo(p0.x, p0.y)
      ctx.lineTo(p1.x, p1.y)
      ctx.lineTo(p2.x, p2.y)
      ctx.lineTo(p3.x, p3.y)
      ctx.closePath()
      if (fill) {
        ctx.fillStyle = fill
        ctx.fill()
      }
      if (stroke) {
        ctx.strokeStyle = stroke
        ctx.lineWidth = lineWidth
        ctx.stroke()
      }
    }

    function drawCityPlatform() {
      drawIsoRect(0.18, 0.24, 10.6, 10.6, -0.34, 'rgba(15, 23, 42, 0.06)', null)
      drawIsoBox(0, 0, 10.4, 10.4, 0.3, -0.3, {
        top: 'rgba(248, 250, 252, 0.96)',
        left: 'rgba(218, 226, 235, 0.92)',
        right: 'rgba(235, 240, 246, 0.96)',
        stroke: 'rgba(255, 255, 255, 1)',
        edgeStroke: 'rgba(15, 23, 42, 0.06)',
      })
      drawIsoRect(0, 0, 9.9, 9.9, 0.004, 'rgba(255, 255, 255, 0.65)', 'rgba(15, 23, 42, 0.045)', 1)

      const roadFill = 'rgba(232, 238, 244, 0.85)'
      const roadStroke = 'rgba(255, 255, 255, 0.75)'
      drawIsoRect(0, 0, 9.8, 1.15, 0.008, roadFill, roadStroke, 0.8)
      drawIsoRect(0, 0, 1.15, 9.8, 0.008, roadFill, roadStroke, 0.8)
      drawIsoRect(0, -4.15, 9.1, 0.78, 0.008, roadFill, roadStroke, 0.7)
      drawIsoRect(0, 4.15, 9.1, 0.78, 0.008, roadFill, roadStroke, 0.7)
      drawIsoRect(-4.15, 0, 0.78, 9.1, 0.008, roadFill, roadStroke, 0.7)
      drawIsoRect(4.15, 0, 0.78, 9.1, 0.008, roadFill, roadStroke, 0.7)

      ctx.save()
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.72)'
      ctx.lineWidth = 1.1
      ctx.setLineDash([6, 8])
      ;[
        [[-4.6, 0], [4.6, 0]],
        [[0, -4.6], [0, 4.6]],
      ].forEach(([a, b]) => {
        const p0 = iso(a[0], a[1], 0.011)
        const p1 = iso(b[0], b[1], 0.011)
        ctx.beginPath()
        ctx.moveTo(p0.x, p0.y)
        ctx.lineTo(p1.x, p1.y)
        ctx.stroke()
      })
      ctx.restore()

      const nodes = [
        [0, 0, 0.28],
        [-1.4, 0, 0.14], [1.4, 0, 0.14],
        [0, -1.4, 0.14], [0, 1.4, 0.14],
        [-4.15, 0, 0.12], [4.15, 0, 0.12],
        [0, -4.15, 0.12], [0, 4.15, 0.12],
      ]
      nodes.forEach(([nx, ny, nr]) => {
        const p = iso(nx, ny, 0.015)
        const s = getScale()
        const grad = ctx.createRadialGradient(p.x, p.y, 1, p.x, p.y, s * nr * 1.9)
        grad.addColorStop(0, 'rgba(5, 150, 105, 0.34)')
        grad.addColorStop(0.55, 'rgba(5, 150, 105, 0.10)')
        grad.addColorStop(1, 'rgba(5, 150, 105, 0)')
        ctx.fillStyle = grad
        ctx.beginPath()
        ctx.ellipse(p.x, p.y, s * nr * 2.1, s * nr * 1.05, 0, 0, Math.PI * 2)
        ctx.fill()

        ctx.beginPath()
        ctx.ellipse(p.x, p.y, s * nr * 0.75, s * nr * 0.38, 0, 0, Math.PI * 2)
        ctx.strokeStyle = 'rgba(5, 150, 105, 0.55)'
        ctx.lineWidth = 1.4
        ctx.stroke()

        ctx.beginPath()
        ctx.arc(p.x, p.y, s * nr * 0.22, 0, Math.PI * 2)
        ctx.fillStyle = '#059669'
        ctx.fill()
      })
    }

    function drawBuilding(b) {
      const { x, y, l, w, h, roofTier, spire } = b
      drawIsoRect(x + 0.14, y + 0.14, l + 0.1, w + 0.1, 0.009, 'rgba(15, 23, 42, 0.065)', null)
      drawIsoBox(x, y, l * 1.06, w * 1.06, 0.08, 0.01, {
        top: 'rgba(248, 250, 252, 0.98)',
        left: 'rgba(203, 213, 225, 0.90)',
        right: 'rgba(226, 232, 240, 0.94)',
        stroke: 'rgba(255, 255, 255, 1)',
        edgeStroke: 'rgba(15, 23, 42, 0.08)',
      })
      drawIsoBox(x, y, l, w, h, 0.09, {
        top: 'rgba(255, 255, 255, 0.99)',
        left: 'rgba(218, 226, 235, 0.93)',
        right: 'rgba(241, 245, 249, 0.97)',
        stroke: 'rgba(255, 255, 255, 1)',
        edgeStroke: 'rgba(15, 23, 42, 0.09)',
      })

      const floors = Math.max(2, Math.floor(h / 0.24))
      const bandH = Math.max(0.06, (h / floors) * 0.42)
      for (let f = 0; f < floors; f++) {
        const fz0 = 0.13 + (h / floors) * f
        const fz1 = fz0 + bandH
        if (fz1 > 0.09 + h - 0.04) continue

        const a0 = iso(x - l * 0.42, y + w * 0.502, fz0)
        const a1 = iso(x + l * 0.42, y + w * 0.502, fz0)
        const a2 = iso(x + l * 0.42, y + w * 0.502, fz1)
        const a3 = iso(x - l * 0.42, y + w * 0.502, fz1)
        ctx.beginPath()
        ctx.moveTo(a0.x, a0.y)
        ctx.lineTo(a1.x, a1.y)
        ctx.lineTo(a2.x, a2.y)
        ctx.lineTo(a3.x, a3.y)
        ctx.closePath()
        ctx.fillStyle = f % 3 === 0 ? 'rgba(148, 163, 184, 0.30)' : 'rgba(100, 116, 139, 0.18)'
        ctx.fill()

        const b0 = iso(x + l * 0.502, y - w * 0.42, fz0)
        const b1 = iso(x + l * 0.502, y + w * 0.42, fz0)
        const b2 = iso(x + l * 0.502, y + w * 0.42, fz1)
        const b3 = iso(x + l * 0.502, y - w * 0.42, fz1)
        ctx.beginPath()
        ctx.moveTo(b0.x, b0.y)
        ctx.lineTo(b1.x, b1.y)
        ctx.lineTo(b2.x, b2.y)
        ctx.lineTo(b3.x, b3.y)
        ctx.closePath()
        ctx.fillStyle = f % 3 === 1 ? 'rgba(148, 163, 184, 0.24)' : 'rgba(100, 116, 139, 0.13)'
        ctx.fill()
      }

      let topZ = 0.09 + h
      if (roofTier) {
        drawIsoBox(x, y, l * 0.56, w * 0.56, roofTier, topZ, {
          top: 'rgba(255, 255, 255, 1)',
          left: 'rgba(203, 213, 225, 0.90)',
          right: 'rgba(226, 232, 240, 0.95)',
          stroke: 'rgba(255, 255, 255, 1)',
          edgeStroke: 'rgba(15, 23, 42, 0.09)',
        })
        topZ += roofTier
      }

      if (spire) {
        const base = iso(x, y, topZ)
        const tip = iso(x, y, topZ + spire)
        ctx.beginPath()
        ctx.moveTo(base.x, base.y)
        ctx.lineTo(tip.x, tip.y)
        ctx.strokeStyle = 'rgba(100, 116, 139, 0.65)'
        ctx.lineWidth = 1.4
        ctx.stroke()

        ctx.beginPath()
        ctx.arc(tip.x, tip.y, 2.2, 0, Math.PI * 2)
        ctx.fillStyle = '#059669'
        ctx.fill()
        ctx.beginPath()
        ctx.arc(tip.x, tip.y, 5.2, 0, Math.PI * 2)
        ctx.fillStyle = 'rgba(5, 150, 105, 0.24)'
        ctx.fill()
      }
    }

    function drawTree(tx, ty, size = 0.22) {
      const s = getScale()
      const shadow = iso(tx + 0.05, ty + 0.05, 0.012)
      ctx.beginPath()
      ctx.ellipse(shadow.x, shadow.y, s * size * 0.9, s * size * 0.45, 0, 0, Math.PI * 2)
      ctx.fillStyle = 'rgba(15, 23, 42, 0.07)'
      ctx.fill()

      const trunkBase = iso(tx, ty, 0.01)
      const trunkTop = iso(tx, ty, size * 0.95)
      ctx.beginPath()
      ctx.moveTo(trunkBase.x, trunkBase.y)
      ctx.lineTo(trunkTop.x, trunkTop.y)
      ctx.strokeStyle = 'rgba(100, 116, 139, 0.65)'
      ctx.lineWidth = Math.max(1.4, s * 0.035)
      ctx.stroke()

      const canopy = iso(tx, ty, size * 1.15)
      const rad = s * size
      const grad = ctx.createRadialGradient(
        canopy.x - rad * 0.3,
        canopy.y - rad * 0.35,
        rad * 0.1,
        canopy.x,
        canopy.y,
        rad,
      )
      grad.addColorStop(0, 'rgba(209, 250, 229, 0.96)')
      grad.addColorStop(0.55, 'rgba(5, 150, 105, 0.42)')
      grad.addColorStop(1, 'rgba(5, 150, 105, 0.18)')
      ctx.beginPath()
      ctx.arc(canopy.x, canopy.y, rad, 0, Math.PI * 2)
      ctx.fillStyle = grad
      ctx.fill()
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.8)'
      ctx.lineWidth = 0.8
      ctx.stroke()
    }

    function drawShelter(sx, sy, rotEW) {
      const l = rotEW ? 1.05 : 0.36
      const w = rotEW ? 0.36 : 1.05
      drawIsoRect(sx + 0.04, sy + 0.04, l, w, 0.01, 'rgba(15, 23, 42, 0.06)', null)
      drawIsoBox(sx, sy, l * 0.92, w * 0.92, 0.32, 0.01, {
        top: 'rgba(224, 242, 254, 0.32)',
        left: 'rgba(186, 230, 253, 0.28)',
        right: 'rgba(224, 242, 254, 0.38)',
        stroke: 'rgba(255, 255, 255, 0.9)',
        edgeStroke: 'rgba(15, 23, 42, 0.12)',
      })
      drawIsoBox(sx, sy, l, w, 0.04, 0.33, {
        top: 'rgba(255, 255, 255, 0.96)',
        left: 'rgba(218, 226, 235, 0.92)',
        right: 'rgba(238, 243, 248, 0.96)',
        stroke: 'rgba(255, 255, 255, 1)',
        edgeStroke: 'rgba(5, 150, 105, 0.24)',
      })
    }

    function drawFloatingSpheres(now) {
      const spheres = [
        { gx: -4.9, gy: -3.2, gz: 1.9, r: 0.95, phase: 0 },
        { gx: -2.8, gy: -5.1, gz: 2.3, r: 0.38, phase: 1.4 },
        { gx: 4.8, gy: 3.3, gz: 0.9, r: 1.05, phase: 2.8 },
        { gx: 5.5, gy: 1.8, gz: 0.4, r: 0.28, phase: 4.1 },
      ]
      const s = getScale()
      spheres.forEach(sp => {
        const bob = Math.sin(now * 0.0012 + sp.phase) * 0.12
        const p = iso(sp.gx, sp.gy, sp.gz + bob)
        const rad = sp.r * s
        const grad = ctx.createRadialGradient(p.x - rad * 0.32, p.y - rad * 0.34, rad * 0.08, p.x, p.y, rad)
        grad.addColorStop(0, 'rgba(255, 255, 255, 0.92)')
        grad.addColorStop(0.55, 'rgba(238, 244, 248, 0.45)')
        grad.addColorStop(0.88, 'rgba(210, 220, 232, 0.35)')
        grad.addColorStop(1, 'rgba(255, 255, 255, 0.72)')

        ctx.beginPath()
        ctx.arc(p.x, p.y, rad, 0, Math.PI * 2)
        ctx.fillStyle = grad
        ctx.fill()
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.85)'
        ctx.lineWidth = 1
        ctx.stroke()
      })
    }

    const BUILDINGS = [
      { x: -2.4, y: -2.5, l: 1.05, w: 0.95, h: 1.48, roofTier: 0.22, spire: 0.55 },
      { x: -1.35, y: -2.9, l: 0.82, w: 0.82, h: 0.96, roofTier: 0.12 },
      { x: -2.9, y: -1.55, l: 0.78, w: 0.72, h: 0.68, roofTier: 0 },
      { x: 2.35, y: -2.45, l: 0.92, w: 1.05, h: 1.28, roofTier: 0.18, spire: 0.42 },
      { x: 1.45, y: -2.75, l: 0.72, w: 0.72, h: 0.78, roofTier: 0 },
      { x: 2.85, y: -1.35, l: 0.82, w: 0.82, h: 0.92, roofTier: 0.12 },
      { x: -2.55, y: 1.75, l: 0.92, w: 1.02, h: 1.12, roofTier: 0.14 },
      { x: -1.65, y: 2.55, l: 0.85, w: 0.78, h: 0.82, roofTier: 0 },
      { x: -2.9, y: 2.85, l: 0.72, w: 0.72, h: 0.58, roofTier: 0 },
      { x: 2.15, y: 2.15, l: 1.02, w: 0.92, h: 1.62, roofTier: 0.24, spire: 0.62 },
      { x: 1.35, y: 2.85, l: 0.78, w: 0.78, h: 0.86, roofTier: 0.1 },
      { x: 2.95, y: 1.55, l: 0.72, w: 0.72, h: 0.66, roofTier: 0 },
      { x: -0.92, y: 0.92, l: 0.42, w: 0.42, h: 0.3, roofTier: 0.06 },
      { x: 0.92, y: -0.92, l: 0.42, w: 0.42, h: 0.3, roofTier: 0.06 },
      { x: 0.92, y: 0.92, l: 0.36, w: 0.36, h: 0.24, roofTier: 0 },
    ]

    const TREES = [
      { x: -1.7, y: -1.5, size: 0.18 },
      { x: -3.2, y: -2.7, size: 0.16 },
      { x: 1.65, y: -1.55, size: 0.17 },
      { x: 3.1, y: -2.9, size: 0.15 },
      { x: -1.6, y: 1.55, size: 0.17 },
      { x: 1.6, y: 1.65, size: 0.18 },
      { x: 3.2, y: 2.85, size: 0.16 },
    ]

    const SHELTERS = [
      { x: -1.1, y: -0.95, rotEW: true },
      { x: 1.15, y: 1.02, rotEW: true },
      { x: -0.98, y: 1.9, rotEW: false },
    ]

    function buildRoundedRectLoop(rx, ry, r, segs = 8) {
      const pts = []
      const corners = [
        { cx: rx - r, cy: ry - r, a0: 0, a1: Math.PI / 2 },
        { cx: -rx + r, cy: ry - r, a0: Math.PI / 2, a1: Math.PI },
        { cx: -rx + r, cy: -ry + r, a0: Math.PI, a1: Math.PI * 1.5 },
        { cx: rx - r, cy: -ry + r, a0: Math.PI * 1.5, a1: Math.PI * 2 },
      ]
      corners.forEach(c => {
        for (let i = 0; i <= segs; i++) {
          const a = c.a0 + (c.a1 - c.a0) * (i / segs)
          pts.push([c.cx + Math.cos(a) * r, c.cy + Math.sin(a) * r])
        }
      })
      return pts
    }

    const ROUTES = {
      loopOuterCW: buildRoundedRectLoop(4.35, 4.35, 0.95, 10),
      loopOuterCCW: buildRoundedRectLoop(3.92, 3.92, 0.82, 10).reverse(),
      loopInnerCW: buildRoundedRectLoop(1.42, 1.42, 0.55, 10),
      nsSouth: [[-0.34, -4.9], [-0.34, 4.9]],
      nsNorth: [[0.34, 4.9], [0.34, -4.9]],
      ewEast: [[-4.9, 0.34], [4.9, 0.34]],
      ewWest: [[4.9, -0.34], [-4.9, -0.34]],
      tramEast: [[-4.9, -0.02], [4.9, -0.02]],
      tramWest: [[4.9, 0.02], [-4.9, 0.02]],
    }

    function samplePolyline(points, t, closed = false) {
      const segCount = closed ? points.length : points.length - 1
      const lengths = []
      let total = 0
      for (let i = 0; i < segCount; i++) {
        const a = points[i]
        const b = points[(i + 1) % points.length]
        const len = Math.hypot(b[0] - a[0], b[1] - a[1])
        lengths.push(len)
        total += len
      }
      let dist = (((t % 1) + 1) % 1) * total
      for (let i = 0; i < segCount; i++) {
        if (dist <= lengths[i] || i === segCount - 1) {
          const a = points[i]
          const b = points[(i + 1) % points.length]
          const localT = lengths[i] > 0 ? dist / lengths[i] : 0
          return {
            x: a[0] + (b[0] - a[0]) * localT,
            y: a[1] + (b[1] - a[1]) * localT,
            dx: b[0] - a[0],
            dy: b[1] - a[1],
          }
        }
        dist -= lengths[i]
      }
      return { x: points[0][0], y: points[0][1], dx: 1, dy: 0 }
    }

    const vehicles = [
      { route: 'loopOuterCW', closed: true, t: 0.04, speed: 0.036, type: 'bus', z: 0.04 },
      { route: 'loopOuterCW', closed: true, t: 0.36, speed: 0.036, type: 'bus', z: 0.04 },
      { route: 'loopOuterCW', closed: true, t: 0.68, speed: 0.036, type: 'bus', z: 0.04 },
      { route: 'loopOuterCCW', closed: true, t: 0.18, speed: 0.042, type: 'shuttle', z: 0.04 },
      { route: 'loopOuterCCW', closed: true, t: 0.62, speed: 0.042, type: 'shuttle', z: 0.04 },
      { route: 'loopInnerCW', closed: true, t: 0.12, speed: 0.088, type: 'shuttle', z: 0.04 },
      { route: 'loopInnerCW', closed: true, t: 0.62, speed: 0.088, type: 'shuttle', z: 0.04 },
      { route: 'ewEast', closed: false, t: 0.15, speed: 0.058, type: 'bus', z: 0.04 },
      { route: 'ewWest', closed: false, t: 0.72, speed: 0.062, type: 'bus', z: 0.04 },
      { route: 'nsSouth', closed: false, t: 0.22, speed: 0.056, type: 'bus', z: 0.04 },
      { route: 'nsNorth', closed: false, t: 0.8, speed: 0.06, type: 'bus', z: 0.04 },
      { route: 'tramEast', closed: false, t: 0.18, speed: 0.068, type: 'tram', z: 0.68 },
      { route: 'tramWest', closed: false, t: 0.74, speed: 0.066, type: 'tram', z: 0.68 },
    ]

    function drawVehicle(v, time) {
      const pts = ROUTES[v.route]
      const pos = samplePolyline(pts, v.t, v.closed)
      const angle = Math.atan2(pos.dy, pos.dx)
      const cosA = Math.cos(angle)
      const sinA = Math.sin(angle)
      const toWorld = (lx, ly, lz) => iso(pos.x + lx * cosA - ly * sinA, pos.y + lx * sinA + ly * cosA, lz)

      const isTram = v.type === 'tram'
      const isShuttle = v.type === 'shuttle'
      const bob = isTram ? 0 : Math.sin(time * 0.005 + v.t * 14) * 0.003
      const baseZ = v.z + bob

      const glowP = iso(pos.x, pos.y, v.z - 0.01)
      const rad = getScale() * (isTram ? 0.56 : isShuttle ? 0.26 : 0.36)
      const g = ctx.createRadialGradient(glowP.x, glowP.y, 1, glowP.x, glowP.y, rad)
      g.addColorStop(0, 'rgba(5, 150, 105, 0.28)')
      g.addColorStop(1, 'rgba(5, 150, 105, 0)')
      ctx.fillStyle = g
      ctx.beginPath()
      ctx.arc(glowP.x, glowP.y, rad, 0, Math.PI * 2)
      ctx.fill()

      drawOrientedBox(
        pos.x + 0.04,
        pos.y + 0.04,
        v.z - 0.015,
        isTram ? 1.48 : isShuttle ? 0.48 : 0.78,
        isTram ? 0.3 : 0.28,
        0.01,
        angle,
        {
          top: 'rgba(15, 23, 42, 0.14)',
          sideA: 'rgba(15, 23, 42, 0.08)',
          sideB: 'rgba(15, 23, 42, 0.08)',
          front: 'rgba(15, 23, 42, 0.08)',
          back: 'rgba(15, 23, 42, 0.08)',
          stroke: 'transparent',
          edgeStroke: 'transparent',
        },
      )

      if (!isTram) {
        const wheelOffsetX = isShuttle ? 0.15 : 0.24
        const wheelOffsetY = 0.135
        ;[wheelOffsetX, -wheelOffsetX].forEach(wx => {
          ;[wheelOffsetY, -wheelOffsetY].forEach(wy => {
            const wp = toWorld(wx, wy, baseZ + 0.04)
            ctx.beginPath()
            ctx.arc(wp.x, wp.y, getScale() * 0.045, 0, Math.PI * 2)
            ctx.fillStyle = '#0F172A'
            ctx.fill()
            ctx.strokeStyle = 'rgba(255,255,255,0.4)'
            ctx.lineWidth = 0.6
            ctx.stroke()
          })
        })
      }

      if (isTram) {
        ;[-0.4, 0.4].forEach(ox => {
          const cx = pos.x + ox * cosA
          const cy = pos.y + ox * sinA
          drawOrientedBox(cx, cy, baseZ + 0.02, 0.68, 0.27, 0.24, angle, {
            top: 'rgba(255, 255, 255, 0.99)',
            sideA: 'rgba(226, 232, 240, 0.96)',
            sideB: 'rgba(241, 245, 249, 0.98)',
            front: 'rgba(15, 23, 42, 0.85)',
            back: 'rgba(30, 41, 59, 0.82)',
            stroke: 'rgba(255, 255, 255, 1)',
            edgeStroke: 'rgba(15, 23, 42, 0.14)',
          })
          drawOrientedBox(cx, cy, baseZ + 0.11, 0.56, 0.285, 0.09, angle, {
            top: 'rgba(15, 23, 42, 0.68)',
            sideA: 'rgba(15, 23, 42, 0.72)',
            sideB: 'rgba(30, 41, 59, 0.76)',
            front: 'rgba(15, 23, 42, 0.82)',
            back: 'rgba(15, 23, 42, 0.80)',
            stroke: 'rgba(255, 255, 255, 0.35)',
            edgeStroke: 'transparent',
          })
          drawOrientedBox(cx, cy, baseZ + 0.26, 0.38, 0.15, 0.035, angle, {
            top: 'rgba(241, 245, 249, 0.96)',
            sideA: 'rgba(203, 213, 225, 0.9)',
            sideB: 'rgba(226, 232, 240, 0.9)',
            front: 'rgba(148, 163, 184, 0.9)',
            back: 'rgba(148, 163, 184, 0.9)',
            stroke: 'rgba(255, 255, 255, 0.85)',
            edgeStroke: 'rgba(15, 23, 42, 0.08)',
          })
        })
        drawOrientedBox(pos.x, pos.y, baseZ + 0.04, 0.16, 0.24, 0.21, angle, {
          top: 'rgba(51, 65, 85, 0.9)',
          sideA: 'rgba(30, 41, 59, 0.92)',
          sideB: 'rgba(51, 65, 85, 0.92)',
          front: 'rgba(15, 23, 42, 0.9)',
          back: 'rgba(15, 23, 42, 0.9)',
          stroke: 'rgba(255,255,255,0.2)',
          edgeStroke: 'transparent',
        })
      } else {
        const len = isShuttle ? 0.46 : 0.76
        const wid = isShuttle ? 0.25 : 0.27
        const hgt = isShuttle ? 0.22 : 0.25
        drawOrientedBox(pos.x, pos.y, baseZ + 0.03, len, wid, 0.07, angle, {
          top: 'rgba(30, 41, 59, 0.94)',
          sideA: 'rgba(15, 23, 42, 0.92)',
          sideB: 'rgba(30, 41, 59, 0.94)',
          front: 'rgba(15, 23, 42, 0.95)',
          back: 'rgba(15, 23, 42, 0.92)',
          stroke: 'rgba(255, 255, 255, 0.2)',
          edgeStroke: 'transparent',
        })
        drawOrientedBox(pos.x, pos.y, baseZ + 0.1, len, wid, hgt - 0.07, angle, {
          top: 'rgba(255, 255, 255, 0.99)',
          sideA: 'rgba(226, 232, 240, 0.96)',
          sideB: 'rgba(241, 245, 249, 0.98)',
          front: 'rgba(15, 23, 42, 0.88)',
          back: 'rgba(51, 65, 85, 0.85)',
          stroke: 'rgba(255, 255, 255, 1)',
          edgeStroke: 'rgba(15, 23, 42, 0.12)',
        })
        drawOrientedBox(pos.x, pos.y, baseZ + 0.12, len * 0.92, wid + 0.015, 0.095, angle, {
          top: 'rgba(15, 23, 42, 0.65)',
          sideA: 'rgba(15, 23, 42, 0.78)',
          sideB: 'rgba(30, 41, 59, 0.82)',
          front: 'rgba(15, 23, 42, 0.88)',
          back: 'rgba(30, 41, 59, 0.84)',
          stroke: 'rgba(255, 255, 255, 0.3)',
          edgeStroke: 'transparent',
        })
        drawOrientedBox(pos.x - 0.02 * cosA, pos.y - 0.02 * sinA, baseZ + hgt + 0.03, len * 0.55, wid * 0.58, 0.032, angle, {
          top: 'rgba(248, 250, 252, 0.98)',
          sideA: 'rgba(203, 213, 225, 0.9)',
          sideB: 'rgba(226, 232, 240, 0.9)',
          front: 'rgba(15, 23, 42, 0.55)',
          back: 'rgba(148, 163, 184, 0.85)',
          stroke: 'rgba(255, 255, 255, 0.95)',
          edgeStroke: 'rgba(15, 23, 42, 0.08)',
        })
      }

      const hlX = isTram ? 0.76 : isShuttle ? 0.24 : 0.39
      ;[0.085, -0.085].forEach(hy => {
        const hp = toWorld(hlX, hy, baseZ + 0.085)
        const beamTip = toWorld(hlX + 0.38, hy * 1.4, baseZ + 0.02)
        ctx.beginPath()
        ctx.moveTo(hp.x, hp.y)
        ctx.lineTo(beamTip.x, beamTip.y)
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.42)'
        ctx.lineWidth = isTram ? 4.2 : 3.2
        ctx.stroke()

        ctx.beginPath()
        ctx.arc(hp.x, hp.y, 1.9, 0, Math.PI * 2)
        ctx.fillStyle = '#FFFFFF'
        ctx.fill()
        ctx.beginPath()
        ctx.arc(hp.x, hp.y, 4.8, 0, Math.PI * 2)
        ctx.fillStyle = 'rgba(255, 255, 255, 0.45)'
        ctx.fill()
      })

      const tlX = -(isTram ? 0.76 : isShuttle ? 0.24 : 0.39)
      ;[0.085, -0.085].forEach(ty => {
        const tp = toWorld(tlX, ty, baseZ + 0.085)
        ctx.beginPath()
        ctx.arc(tp.x, tp.y, 1.5, 0, Math.PI * 2)
        ctx.fillStyle = 'rgba(190, 18, 60, 0.75)'
        ctx.fill()
      })

      const beacon = toWorld(0, 0, baseZ + (isTram ? 0.32 : isShuttle ? 0.28 : 0.315))
      ctx.beginPath()
      ctx.arc(beacon.x, beacon.y, 2.3, 0, Math.PI * 2)
      ctx.fillStyle = '#059669'
      ctx.fill()
    }

    function drawRoutePulse(points, z, phase, speedOffset = 0, closed = false) {
      ctx.save()
      ctx.beginPath()
      points.forEach((pt, i) => {
        const p = iso(pt[0], pt[1], z)
        if (i === 0) ctx.moveTo(p.x, p.y)
        else ctx.lineTo(p.x, p.y)
      })
      if (closed) ctx.closePath()
      ctx.strokeStyle = 'rgba(5, 150, 105, 0.32)'
      ctx.lineWidth = 2
      ctx.setLineDash([12, 18])
      ctx.lineDashOffset = -(phase * 0.045 + speedOffset)
      ctx.stroke()

      ctx.strokeStyle = 'rgba(5, 150, 105, 0.12)'
      ctx.lineWidth = 5.5
      ctx.setLineDash([])
      ctx.stroke()
      ctx.restore()
    }

    function drawElevatedTramway() {
      ;[-3.4, -1.6, 1.6, 3.4].forEach(px => {
        drawIsoBox(px, 0, 0.16, 0.24, 0.62, 0.02, {
          top: 'rgba(241, 245, 249, 0.9)',
          left: 'rgba(203, 213, 225, 0.8)',
          right: 'rgba(226, 232, 240, 0.85)',
          edgeStroke: 'rgba(15, 23, 42, 0.06)',
        })
      })
      drawIsoBox(0, 0, 9.8, 0.62, 0.07, 0.6, {
        top: 'rgba(255, 255, 255, 0.82)',
        left: 'rgba(226, 232, 240, 0.72)',
        right: 'rgba(241, 245, 249, 0.78)',
        stroke: 'rgba(255, 255, 255, 0.95)',
        edgeStroke: 'rgba(5, 150, 105, 0.22)',
      })
    }

    let lastTime = performance.now()
    const render = now => {
      const dt = Math.min((now - lastTime) / 1000, 0.05)
      lastTime = now

      if (!isDragging) {
        baseOrbitYaw = Math.sin(now * 0.00028) * 0.12
      }

      yaw += (targetYaw - yaw) * 0.06
      offsetX += (targetOffsetX - offsetX) * 0.06
      offsetY += (targetOffsetY - offsetY) * 0.06

      ctx.save()
      ctx.scale(dpr, dpr)
      ctx.clearRect(0, 0, width, height)

      drawCityPlatform()
      drawFloatingSpheres(now)
      drawRoutePulse(ROUTES.loopOuterCW, 0.018, now, 0, true)
      drawRoutePulse(ROUTES.loopInnerCW, 0.018, now, 18, true)
      drawRoutePulse(ROUTES.ewEast, 0.02, now, 0)
      drawRoutePulse(ROUTES.ewWest, 0.02, -now, 40)
      drawRoutePulse(ROUTES.nsSouth, 0.02, now, 20)
      drawRoutePulse(ROUTES.nsNorth, 0.02, -now, 60)

      vehicles.forEach(v => {
        v.t = (v.t + v.speed * dt) % 1
      })

      const drawQueue = []
      BUILDINGS.forEach(b => drawQueue.push({ depth: b.x + b.y, draw: () => drawBuilding(b) }))
      TREES.forEach(tr => drawQueue.push({ depth: tr.x + tr.y, draw: () => drawTree(tr.x, tr.y, tr.size) }))
      SHELTERS.forEach(sh => drawQueue.push({ depth: sh.x + sh.y, draw: () => drawShelter(sh.x, sh.y, sh.rotEW) }))
      vehicles
        .filter(v => v.type !== 'tram')
        .forEach(v => {
          const p = samplePolyline(ROUTES[v.route], v.t, v.closed)
          drawQueue.push({ depth: p.x + p.y + 0.05, draw: () => drawVehicle(v, now) })
        })

      drawQueue.sort((a, b) => a.depth - b.depth)
      drawQueue.forEach(item => item.draw())

      drawElevatedTramway()
      drawRoutePulse(ROUTES.tramEast, 0.68, now, 10)
      vehicles.filter(v => v.type === 'tram').forEach(v => drawVehicle(v, now))

      ctx.restore()
      animId = requestAnimationFrame(render)
    }

    animId = requestAnimationFrame(render)

    return () => {
      if (animId) cancelAnimationFrame(animId)
      canvas.removeEventListener('pointerdown', onPointerDown)
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)
      window.removeEventListener('resize', resize)
    }
  }, [])

  return (
    <div style={{ position: 'relative', width: '100vw', height: '100vh', overflow: 'hidden' }}>
      <div className="liquid-canvas-grid" aria-hidden="true" />
      <div className="liquid-backdrop" aria-hidden="true">
        <div className="pearl-blob pearl-blob-1" />
        <div className="pearl-blob pearl-blob-2" />
        <div className="pearl-blob pearl-blob-3" />
      </div>

      <canvas
        ref={canvasRef}
        id="city-canvas"
        aria-label="Interactive 3D isometric smart city transit network with moving buses and trams"
      />

      {/* Clean Frosted Glass Header */}
      <header className="landing-top-header landing-glass liquid-glass">
        <div className="liquid-refract-layer" aria-hidden="true" />
        <div className="landing-glass-content">
          <div style={{ minWidth: 0 }}>
            <h1 className="landing-title">
              Public Transport Demand Forecasting and Dynamic Fleet Allocation Optimizer
            </h1>
            <p className="landing-subtitle">
              Autonomous Transit Intelligence &amp; Real-Time Capacity Routing
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
            <div className="verified-pill">
              <span className="sage-live-dot" aria-hidden="true" />
              <span>Verified</span>
            </div>
            <button type="button" className="landing-cta-btn" onClick={onEnterDashboard}>
              Open Dashboard &rarr;
            </button>
          </div>
        </div>
      </header>

      {/* Bottom Live Control Bar */}
      <footer className="landing-bottom-dock landing-glass liquid-glass" role="region" aria-label="Live glass optics controls">
        <div className="liquid-refract-layer" aria-hidden="true" />
        <div className="landing-dock-content">
          <label className="dock-control">
            <span className="micro-label">Blur</span>
            <input
              className="glass-slider"
              type="range"
              min="0"
              max="40"
              step="1"
              value={blur}
              onChange={e => setBlur(Number(e.target.value))}
            />
            <span className="dock-val">{blur}px</span>
          </label>

          <div className="dock-divider" aria-hidden="true" />

          <label className="dock-control">
            <span className="micro-label">Opacity</span>
            <input
              className="glass-slider"
              type="range"
              min="0.35"
              max="0.90"
              step="0.01"
              value={opacity}
              onChange={e => setOpacity(Number(e.target.value))}
            />
            <span className="dock-val">{opacity.toFixed(2)}</span>
          </label>

          <div className="dock-divider" aria-hidden="true" />

          <label className="dock-control">
            <span className="micro-label">Refraction</span>
            <input
              className="glass-slider"
              type="range"
              min="0"
              max="25"
              step="1"
              value={refract}
              onChange={e => setRefract(Number(e.target.value))}
            />
            <span className="dock-val">{refract}</span>
          </label>

          <div className="dock-divider" aria-hidden="true" />

          <button
            type="button"
            className="landing-cta-btn"
            onClick={() => {
              setBlur(DEFAULTS.blur)
              setOpacity(DEFAULTS.opacity)
              setRefract(DEFAULTS.refract)
            }}
          >
            Reset
          </button>
        </div>
      </footer>
    </div>
  )
}
