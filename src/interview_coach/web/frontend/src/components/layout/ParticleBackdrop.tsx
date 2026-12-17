import { useEffect, useRef } from 'react'

type Particle = {
  x: number
  y: number
  vx: number
  vy: number
  radius: number
  tone: 0 | 1 | 2
}

const COLORS = [
  'rgba(24, 146, 128, ',
  'rgba(45, 136, 176, ',
  'rgba(205, 145, 54, ',
] as const

/**
 * Fixed, low-contrast node network inspired by modern AI product landing pages.
 * It stays behind the workspace and reacts gently to the pointer without
 * intercepting clicks or interfering with the page's reading surface.
 */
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
    let particles: Particle[] = []
    let frame = 0
    let visible = !document.hidden
    const pointer = { x: width * 0.72, y: height * 0.26, active: false, strength: 0 }

    const resize = () => {
      width = window.innerWidth
      height = window.innerHeight
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

      const count = Math.max(28, Math.min(78, Math.round((width * height) / 23000)))
      const previous = particles
      particles = Array.from({ length: count }, (_, index) => {
        const old = previous[index]
        return old ?? {
          x: Math.random() * width,
          y: Math.random() * height,
          vx: (Math.random() - 0.5) * 0.12,
          vy: (Math.random() - 0.5) * 0.12,
          radius: Math.random() * 1.2 + 0.8,
          tone: (Math.random() > 0.9 ? 2 : Math.random() > 0.52 ? 1 : 0) as 0 | 1 | 2,
        }
      })
    }

    const draw = () => {
      ctx.clearRect(0, 0, width, height)

      const pointerGlow = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 170)
      pointerGlow.addColorStop(0, `rgba(35, 177, 154, ${0.16 * pointer.strength})`)
      pointerGlow.addColorStop(0.48, `rgba(67, 161, 194, ${0.075 * pointer.strength})`)
      pointerGlow.addColorStop(1, 'rgba(67, 161, 194, 0)')
      ctx.fillStyle = pointerGlow
      ctx.fillRect(pointer.x - 170, pointer.y - 170, 340, 340)

      const linkDistance = width < 720 ? 115 : 155
      for (let i = 0; i < particles.length; i += 1) {
        const a = particles[i]
        const adx = pointer.x - a.x
        const ady = pointer.y - a.y
        const aDist = Math.hypot(adx, ady)
        const aInfluence = pointer.active ? Math.max(0, 1 - aDist / 210) : 0
        if (aInfluence > 0) {
          const pull = aInfluence * 0.012 * pointer.strength
          a.vx += adx * pull
          a.vy += ady * pull
        }

        for (let j = i + 1; j < particles.length; j += 1) {
          const b = particles[j]
          const dx = b.x - a.x
          const dy = b.y - a.y
          const distance = Math.hypot(dx, dy)
          if (distance > linkDistance) continue
          const bInfluence = pointer.active ? Math.max(0, 1 - Math.hypot(pointer.x - b.x, pointer.y - b.y) / 210) : 0
          const local = Math.max(aInfluence, bInfluence)
          const alpha = (1 - distance / linkDistance) * (0.13 + local * 0.42 * pointer.strength)
          ctx.strokeStyle = local > 0
            ? `rgba(24, 146, 128, ${alpha})`
            : `rgba(70, 105, 128, ${alpha})`
          ctx.lineWidth = 0.55 + local * 0.45
          ctx.beginPath()
          ctx.moveTo(a.x, a.y)
          ctx.lineTo(b.x, b.y)
          ctx.stroke()
        }
      }

      for (const particle of particles) {
        const distance = Math.hypot(pointer.x - particle.x, pointer.y - particle.y)
        const influence = pointer.active ? Math.max(0, 1 - distance / 210) : 0
        const alpha = 0.42 + influence * 0.52 * pointer.strength
        ctx.fillStyle = COLORS[particle.tone] + alpha + ')'
        ctx.beginPath()
        ctx.arc(particle.x, particle.y, particle.radius + influence * 0.75, 0, Math.PI * 2)
        ctx.fill()
      }
    }

    const tick = () => {
      if (!visible) return
      pointer.strength += ((pointer.active ? 1 : 0) - pointer.strength) * 0.065
      if (!reduceMotion) {
        for (const particle of particles) {
          particle.x += particle.vx
          particle.y += particle.vy
          particle.vx *= 0.992
          particle.vy *= 0.992
          if (particle.x < -10) particle.x = width + 10
          if (particle.x > width + 10) particle.x = -10
          if (particle.y < -10) particle.y = height + 10
          if (particle.y > height + 10) particle.y = -10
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
      <canvas ref={canvasRef} className="h-full w-full opacity-90" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_76%_8%,rgba(45,136,176,0.055),transparent_32rem),radial-gradient(circle_at_12%_36%,rgba(24,146,128,0.04),transparent_28rem)] dark:opacity-70" />
    </div>
  )
}
