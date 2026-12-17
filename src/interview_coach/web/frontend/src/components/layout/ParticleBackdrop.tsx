import { useEffect, useRef } from 'react'

type Node = {
  x: number
  y: number
  vx: number
  vy: number
  radius: number
  alpha: number
  tone: number
  layer: number
}

const COLORS = [
  [24, 146, 128],
  [45, 136, 176],
  [205, 145, 54],
  [101, 116, 139],
] as const

function rgba(tone: number, alpha: number) {
  const [r, g, b] = COLORS[tone % COLORS.length]
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

export function ParticleBackdrop() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let width = window.innerWidth
    let height = window.innerHeight
    let dpr = Math.min(window.devicePixelRatio || 1, 2)
    let nodes: Node[] = []
    let frame = 0
    let visible = !document.hidden
    const pointer = { x: width * 0.76, y: height * 0.2, active: false, strength: 0 }

    const makeNode = (layer: number): Node => {
      const fine = layer === 0
      return {
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * (fine ? 0.022 : 0.045),
        vy: (Math.random() - 0.5) * (fine ? 0.022 : 0.045),
        radius: fine ? Math.random() * 0.7 + 0.35 : Math.random() * 1.45 + 0.6,
        alpha: fine ? Math.random() * 0.16 + 0.14 : Math.random() * 0.34 + 0.25,
        tone: Math.random() > 0.91 ? 2 : Math.random() > 0.4 ? 1 : 0,
        layer,
      }
    }

    const resize = () => {
      width = window.innerWidth
      height = window.innerHeight
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

      const compact = width < 720
      const total = Math.max(130, Math.min(compact ? 280 : 470, Math.round((width * height) / (compact ? 2300 : 3200))))
      const fineCount = Math.round(total * 0.58)
      if (nodes.length < total) {
        nodes.push(...Array.from({ length: total - nodes.length }, (_, i) => makeNode(i < fineCount ? 0 : 1)))
      } else if (nodes.length > total) {
        nodes.length = total
      }
      for (const node of nodes) {
        if (node.x > width) node.x = Math.random() * width
        if (node.y > height) node.y = Math.random() * height
      }
    }

    const drawGlow = () => {
      if (!pointer.active || pointer.strength < 0.02) return
      const radius = width < 720 ? 150 : 235
      const glow = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, radius)
      glow.addColorStop(0, `rgba(35, 177, 154, ${0.16 * pointer.strength})`)
      glow.addColorStop(0.25, `rgba(66, 161, 194, ${0.085 * pointer.strength})`)
      glow.addColorStop(0.62, 'rgba(66, 161, 194, 0.026)')
      glow.addColorStop(1, 'rgba(66, 161, 194, 0)')
      ctx.fillStyle = glow
      ctx.fillRect(pointer.x - radius, pointer.y - radius, radius * 2, radius * 2)

      for (let ring = 0; ring < 3; ring += 1) {
        const ringRadius = 32 + ring * 52 + Math.sin(performance.now() / 850 + ring) * 7
        ctx.beginPath()
        ctx.arc(pointer.x, pointer.y, ringRadius, 0, Math.PI * 2)
        ctx.strokeStyle = rgba(0, (0.065 - ring * 0.015) * pointer.strength)
        ctx.lineWidth = 0.65
        ctx.stroke()
      }
    }

    const draw = () => {
      ctx.clearRect(0, 0, width, height)
      drawGlow()

      const influenceRadius = width < 720 ? 92 : 138
      const influence = nodes.map((node) => pointer.active
        ? Math.max(0, 1 - Math.hypot(pointer.x - node.x, pointer.y - node.y) / influenceRadius)
        : 0)

      const major = nodes.map((node, index) => ({ node, index })).filter(({ node }) => node.layer === 1)
      const regularLink = width < 720 ? 112 : 148
      const pointerLink = width < 720 ? 128 : 182

      for (let i = 0; i < major.length; i += 1) {
        const a = major[i]
        for (let j = i + 1; j < major.length; j += 1) {
          const b = major[j]
          const dx = b.node.x - a.node.x
          const dy = b.node.y - a.node.y
          const distance = Math.hypot(dx, dy)
          const local = Math.max(influence[a.index], influence[b.index])
          const maxDistance = regularLink + local * (pointerLink - regularLink)
          if (distance > maxDistance) continue
          const edgeFade = 1 - distance / maxDistance
          const alpha = edgeFade * (0.105 + local * 0.38 * pointer.strength)
          ctx.strokeStyle = local > 0.02 ? rgba(0, alpha) : `rgba(92, 112, 135, ${alpha})`
          ctx.lineWidth = 0.45 + local * 0.75
          ctx.beginPath()
          ctx.moveTo(a.node.x, a.node.y)
          ctx.lineTo(b.node.x, b.node.y)
          ctx.stroke()
        }
      }

      for (const node of nodes) {
        const index = nodes.indexOf(node)
        const local = influence[index]
        ctx.fillStyle = rgba(node.tone, Math.min(0.82, node.alpha + local * 0.42 * pointer.strength))
        ctx.beginPath()
        ctx.arc(node.x, node.y, node.radius + local * 0.9, 0, Math.PI * 2)
        ctx.fill()

        if (local > 0.38) {
          ctx.strokeStyle = rgba(node.tone, local * 0.2 * pointer.strength)
          ctx.lineWidth = 0.55
          ctx.beginPath()
          ctx.arc(node.x, node.y, node.radius + 4 + local * 5, 0, Math.PI * 2)
          ctx.stroke()
        }
      }
    }

    const tick = () => {
      if (!visible) return
      pointer.strength += ((pointer.active ? 1 : 0) - pointer.strength) * 0.075
      if (!reduceMotion) {
        for (const node of nodes) {
          const d = Math.hypot(pointer.x - node.x, pointer.y - node.y)
          const local = pointer.active ? Math.max(0, 1 - d / 155) : 0
          if (local > 0) {
            const pull = local * (node.layer === 0 ? 0.00065 : 0.0018) * pointer.strength
            node.vx += (pointer.x - node.x) * pull
            node.vy += (pointer.y - node.y) * pull
          }
          node.x += node.vx
          node.y += node.vy
          node.vx *= 0.988
          node.vy *= 0.988
          if (node.x < -12) node.x = width + 12
          if (node.x > width + 12) node.x = -12
          if (node.y < -12) node.y = height + 12
          if (node.y > height + 12) node.y = -12
        }
      }
      draw()
      frame = window.requestAnimationFrame(tick)
    }

    const move = (event: PointerEvent) => {
      pointer.x = event.clientX
      pointer.y = event.clientY
      pointer.active = true
    }
    const leave = () => {
      pointer.active = false
    }
    const visibility = () => {
      visible = !document.hidden
      if (visible && !reduceMotion) {
        window.cancelAnimationFrame(frame)
        frame = window.requestAnimationFrame(tick)
      }
    }

    resize()
    draw()
    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', move, { passive: true })
    document.documentElement.addEventListener('pointerleave', leave)
    document.addEventListener('visibilitychange', visibility)
    if (reduceMotion) {
      window.addEventListener('pointerdown', move, { passive: true })
    } else {
      frame = window.requestAnimationFrame(tick)
    }

    return () => {
      window.cancelAnimationFrame(frame)
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', move)
      document.documentElement.removeEventListener('pointerleave', leave)
      document.removeEventListener('visibilitychange', visibility)
      if (reduceMotion) window.removeEventListener('pointerdown', move)
    }
  }, [])

  return (
    <div className="particle-backdrop pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
      <canvas ref={canvasRef} className="h-full w-full" />
    </div>
  )
}
