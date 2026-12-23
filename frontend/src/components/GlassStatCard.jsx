import React from 'react'
import { Box, Card, CardContent, Typography } from '@mui/material'
import { GLASS_CARD_SX } from '../theme'

export default function GlassStatCard({ title, value, subtitle, icon: Icon, badge }) {
  return (
    <Card
      className="liquid-glass"
      sx={{
        ...GLASS_CARD_SX,
        height: '100%',
        transition: 'transform 0.2s ease, box-shadow 0.2s ease',
        '&:hover': {
          transform: 'translateY(-2px)',
        },
      }}
    >
      <CardContent sx={{ p: 2.25 }}>
        <Box sx={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', mb: 1.5 }}>
          <Typography
            variant="caption"
            sx={{ color: '#64748B', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em' }}
          >
            {title}
          </Typography>
          {Icon && (
            <Box
              sx={{
                width: 38,
                height: 38,
                borderRadius: '50%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: 'rgba(255, 255, 255, 0.78)',
                border: '1px solid rgba(255, 255, 255, 0.9)',
                boxShadow: '0 4px 12px rgba(15, 23, 42, 0.04), inset 0 1px 1px rgba(255, 255, 255, 0.95)',
                color: '#0F172A',
              }}
            >
              <Icon fontSize="small" />
            </Box>
          )}
        </Box>

        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1 }}>
          <Typography variant="h4" sx={{ fontWeight: 300, color: '#0F172A', lineHeight: 1.1 }}>
            {value}
          </Typography>
          {badge}
        </Box>

        {subtitle && (
          <Typography variant="caption" sx={{ color: '#64748B', display: 'block', mt: 0.75 }}>
            {subtitle}
          </Typography>
        )}
      </CardContent>
    </Card>
  )
}
