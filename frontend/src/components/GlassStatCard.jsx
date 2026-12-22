import React from 'react'
import { Box, Card, CardContent, Typography } from '@mui/material'
import { GLASS_CARD_SX } from '../theme'

export default function GlassStatCard({ title, value, subtitle, icon: Icon, accent = '#38bdf8', badge }) {
  return (
    <Card
      sx={{
        ...GLASS_CARD_SX,
        height: '100%',
        transition: 'transform 0.18s ease, border-color 0.18s ease',
        '&:hover': {
          transform: 'translateY(-2px)',
          borderColor: `${accent}66`,
        },
      }}
    >
      <CardContent sx={{ p: 2.25 }}>
        <Box sx={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', mb: 1.5 }}>
          <Typography
            variant="caption"
            sx={{ color: 'text.secondary', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.07em' }}
          >
            {title}
          </Typography>
          {Icon && (
            <Box
              sx={{
                width: 36,
                height: 36,
                borderRadius: 2,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: `${accent}22`,
                border: `1px solid ${accent}44`,
                color: accent,
              }}
            >
              <Icon fontSize="small" />
            </Box>
          )}
        </Box>

        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1 }}>
          <Typography variant="h4" sx={{ fontWeight: 800, color: 'text.primary', lineHeight: 1.1 }}>
            {value}
          </Typography>
          {badge}
        </Box>

        {subtitle && (
          <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 0.75 }}>
            {subtitle}
          </Typography>
        )}
      </CardContent>
    </Card>
  )
}
