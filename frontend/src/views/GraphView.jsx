import { useEffect, useRef, useState } from 'react'
import { useMemory } from '../hooks/useCodex.js'

// Simple canvas-based memory graph — no external dep needed
// Draws nodes as dots with type-based colors, animated
export default function GraphView() {
  const { items } = useMemory()
  const canvasRef = useRef(null)
  const animRef   = useRef(null)
  const nodesRef  = useRef([])

  const TYPE_COLOR = {
    pdf:          '#00d4ff',
    md:           '#00ff9d',
    txt:          '#7a91a8',
    docx:         '#a78bfa',
    terminal:     '#ff6b2b',
    conversation: '#ffd700',
    manual:       '#ff3b5c',
    jsonl:        '#f97316',
  }

  useEffect(() => {
    if (!items.length) return
    const canvas = canvasRef.current
    if (!canvas) return

    const W = canvas.offsetWidth
    const H = canvas.offsetHeight
    canvas.width  = W
    canvas.height = H
    const ctx = canvas.getContext('2d')

    // Build nodes — cluster by source_type
    const typeGroups = {}
    items.forEach(item => {
      const t = item.source_type || 'txt'
      if (!typeGroups[t]) typeGroups[t] = []
      typeGroups[t].push(item)
    })

    const types = Object.keys(typeGroups)
    const nodes = []

    types.forEach((type, ti) => {
      const angle = (ti / types.length) * Math.PI * 2
      const cx = W / 2 + Math.cos(angle) * (W * 0.22)
      const cy = H / 2 + Math.sin(angle) * (H * 0.22)

      typeGroups[type].forEach((item, ii) => {
        const spread = Math.min(60 + typeGroups[type].length * 3, 120)
        const a2 = (ii / typeGroups[type].length) * Math.PI * 2
        nodes.push({
          id: item.id,
          x:  cx + Math.cos(a2) * (spread * 0.5 + Math.random() * spread * 0.5),
          y:  cy + Math.sin(a2) * (spread * 0.5 + Math.random() * spread * 0.5),
          vx: (Math.random() - 0.5) * 0.2,
          vy: (Math.random() - 0.5) * 0.2,
          r:  3 + Math.min((item.tags?.length || 0), 4),
          color: TYPE_COLOR[item.source_type] || '#7a91a8',
          type: item.source_type,
          label: item.source?.split('/').pop() || '',
        })
      })
    })

    nodesRef.current = nodes

    let t = 0
    function draw() {
      ctx.clearRect(0, 0, W, H)
      t += 0.008

      const n = nodesRef.current

      // Draw edges between nearby nodes of same type
      n.forEach((a, i) => {
        n.slice(i + 1).forEach(b => {
          if (a.type !== b.type) return
          const dx = a.x - b.x
          const dy = a.y - b.y
          const dist = Math.sqrt(dx * dx + dy * dy)
          if (dist > 80) return
          ctx.beginPath()
          ctx.moveTo(a.x, a.y)
          ctx.lineTo(b.x, b.y)
          const alpha = (1 - dist / 80) * 0.15
          ctx.strokeStyle = `rgba(${hexToRgb(a.color)}, ${alpha})`
          ctx.lineWidth = 1
          ctx.stroke()
        })
      })

      // Draw nodes
      n.forEach(node => {
        // Gentle float
        node.x += node.vx + Math.sin(t + node.r) * 0.08
        node.y += node.vy + Math.cos(t + node.r) * 0.06

        // Soft boundary
        if (node.x < 20 || node.x > W - 20) node.vx *= -0.8
        if (node.y < 20 || node.y > H - 20) node.vy *= -0.8

        // Damping
        node.vx *= 0.995
        node.vy *= 0.995

        // Glow
        const grd = ctx.createRadialGradient(node.x, node.y, 0, node.x, node.y, node.r * 3)
        grd.addColorStop(0, `rgba(${hexToRgb(node.color)}, 0.25)`)
        grd.addColorStop(1, 'rgba(0,0,0,0)')
        ctx.beginPath()
        ctx.arc(node.x, node.y, node.r * 3, 0, Math.PI * 2)
        ctx.fillStyle = grd
        ctx.fill()

        // Core dot
        ctx.beginPath()
        ctx.arc(node.x, node.y, node.r, 0, Math.PI * 2)
        ctx.fillStyle = node.color
        ctx.fill()
      })

      animRef.current = requestAnimationFrame(draw)
    }

    draw()
    return () => cancelAnimationFrame(animRef.current)
  }, [items])

  // Legend
  const types = [...new Set(items.map(i => i.source_type).filter(Boolean))]

  return (
    <div className="view-graph">
      {items.length === 0 ? (
        <div className="graph-empty">
          <div className="graph-empty-icon">◎</div>
          <div className="graph-empty-text">No memory nodes yet</div>
        </div>
      ) : (
        <>
          <canvas ref={canvasRef} className="graph-canvas" />
          <div className="graph-overlay">
            <div className="graph-label">memory graph · {items.length} nodes</div>
            <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 5 }}>
              {types.map(t => (
                <div key={t} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 10, color: 'var(--text-muted)' }}>
                  <span style={{
                    width: 7, height: 7, borderRadius: '50%',
                    background: TYPE_COLOR[t] || '#7a91a8',
                    boxShadow: `0 0 4px ${TYPE_COLOR[t] || '#7a91a8'}`,
                    display: 'inline-block', flexShrink: 0,
                  }}/>
                  {t}
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

// Helper
const TYPE_COLOR = {
  pdf: '#00d4ff', md: '#00ff9d', txt: '#7a91a8',
  docx: '#a78bfa', terminal: '#ff6b2b', conversation: '#ffd700',
  manual: '#ff3b5c', jsonl: '#f97316',
}

function hexToRgb(hex) {
  const r = parseInt(hex.slice(1, 3), 16)
  const g = parseInt(hex.slice(3, 5), 16)
  const b = parseInt(hex.slice(5, 7), 16)
  return `${r},${g},${b}`
}
