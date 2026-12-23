import React, { useEffect, useState } from 'react'
import { Box, Button, Slider, Typography } from '@mui/material'
import RestartAltIcon from '@mui/icons-material/RestartAlt'

const DEFAULTS = {
  blur: 22,
  opacity: 0.62,
  refract: 8,
}

export default function LiquidGlassDock() {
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
      const xPct = ((e.clientX / window.innerWidth) * 100).toFixed(2)
      const yPct = ((e.clientY / window.innerHeight) * 100).toFixed(2)
      document.documentElement.style.setProperty('--mouse-x', `${xPct}%`)
      document.documentElement.style.setProperty('--mouse-y', `${yPct}%`)
    }
    window.addEventListener('mousemove', onMove, { passive: true })
    return () => window.removeEventListener('mousemove', onMove)
  }, [])

  const handleReset = () => {
    setBlur(DEFAULTS.blur)
    setOpacity(DEFAULTS.opacity)
    setRefract(DEFAULTS.refract)
  }

  return (
    <Box
      className="liquid-glass"
      sx={{
        position: 'fixed',
        bottom: 14,
        left: { xs: 12, md: 268 },
        right: 16,
        zIndex: 1200,
        borderRadius: 999,
        px: 2.5,
        py: 1,
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 2.5,
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, minWidth: 160 }}>
        <Typography
          variant="caption"
          sx={{ color: '#64748B', fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase' }}
        >
          Blur {blur}px
        </Typography>
        <Slider
          size="small"
          value={blur}
          min={0}
          max={40}
          step={1}
          onChange={(_, v) => setBlur(v)}
          sx={{ width: 95, color: '#0F172A' }}
        />
      </Box>

      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, minWidth: 175 }}>
        <Typography
          variant="caption"
          sx={{ color: '#64748B', fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase' }}
        >
          Opacity {opacity.toFixed(2)}
        </Typography>
        <Slider
          size="small"
          value={opacity}
          min={0.35}
          max={0.9}
          step={0.01}
          onChange={(_, v) => setOpacity(v)}
          sx={{ width: 95, color: '#0F172A' }}
        />
      </Box>

      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, minWidth: 185 }}>
        <Typography
          variant="caption"
          sx={{ color: '#64748B', fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase' }}
        >
          Refraction {refract}
        </Typography>
        <Slider
          size="small"
          value={refract}
          min={0}
          max={25}
          step={1}
          onChange={(_, v) => setRefract(v)}
          sx={{ width: 95, color: '#0F172A' }}
        />
      </Box>

      <Button size="small" variant="outlined" startIcon={<RestartAltIcon />} onClick={handleReset}>
        Reset
      </Button>
    </Box>
  )
}
