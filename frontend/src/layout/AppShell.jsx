import React, { useEffect, useState } from 'react'
import {
  AppBar,
  Box,
  Chip,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material'
import MenuIcon from '@mui/icons-material/Menu'
import DashboardIcon from '@mui/icons-material/Dashboard'
import TimelineIcon from '@mui/icons-material/Timeline'
import HubIcon from '@mui/icons-material/Hub'
import AltRouteIcon from '@mui/icons-material/AltRoute'
import DirectionsBusIcon from '@mui/icons-material/DirectionsBus'
import MapIcon from '@mui/icons-material/Map'
import ScienceIcon from '@mui/icons-material/Science'
import AssessmentIcon from '@mui/icons-material/Assessment'
import { transitApi } from '../api/client'
import LiquidGlassDock from '../components/LiquidGlassDock'

export const DRAWER_WIDTH = 252

export const NAV_ITEMS = [
  { key: 'overview', label: 'Overview Dashboard', icon: DashboardIcon },
  { key: 'forecasting', label: 'Demand Forecasting', icon: TimelineIcon },
  { key: 'allocation', label: 'Fleet Allocation', icon: HubIcon },
  { key: 'routes', label: 'Route Management', icon: AltRouteIcon },
  { key: 'buses', label: 'Bus Management', icon: DirectionsBusIcon },
  { key: 'map', label: 'Interactive Map', icon: MapIcon },
  { key: 'simulation', label: 'Simulation', icon: ScienceIcon },
  { key: 'analytics', label: 'Analytics', icon: AssessmentIcon },
]

export default function AppShell({ activePage, onNavigate, onBackToLanding, children }) {
  const theme = useTheme()
  const isMobile = useMediaQuery(theme.breakpoints.down('md'))
  const [mobileOpen, setMobileOpen] = useState(false)
  const [apiStatus, setApiStatus] = useState('checking')

  useEffect(() => {
    let mounted = true
    transitApi
      .getHealth()
      .then(res => {
        if (mounted) setApiStatus(res.status === 'ok' ? 'online' : 'degraded')
      })
      .catch(() => {
        if (mounted) setApiStatus('offline')
      })
    return () => {
      mounted = false
    }
  }, [activePage])

  const statusColor = apiStatus === 'online' ? '#059669' : apiStatus === 'offline' ? '#BE123C' : '#B45309'
  const statusLabel = apiStatus === 'online' ? 'Verified · Live' : apiStatus === 'offline' ? 'Offline' : 'Checking'

  const drawerContent = (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%', p: 2 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, px: 1, py: 1.5, mb: 2 }}>
        <Box
          className="refract-edge"
          sx={{
            width: 40,
            height: 40,
            borderRadius: '50%',
            background: 'rgba(255, 255, 255, 0.85)',
            border: '1px solid rgba(255, 255, 255, 0.9)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 6px 16px rgba(15, 23, 42, 0.06), inset 0 1px 1px rgba(255, 255, 255, 0.95)',
          }}
        >
          <DirectionsBusIcon sx={{ color: '#0F172A', fontSize: 20 }} />
        </Box>
        <Box>
          <Typography variant="subtitle1" sx={{ fontWeight: 600, lineHeight: 1.1, color: '#0F172A' }}>
            SMART TRANSIT
          </Typography>
          <Typography variant="caption" sx={{ color: '#64748B', fontSize: '0.68rem', letterSpacing: '0.03em' }}>
            AI Fleet &amp; Demand Optimizer
          </Typography>
        </Box>
      </Box>

      <Typography
        variant="caption"
        sx={{ px: 1.5, mb: 1, color: '#64748B', fontWeight: 600, letterSpacing: '0.06em', fontSize: '0.66rem' }}
      >
        OPERATIONS
      </Typography>

      <List sx={{ flex: 1, p: 0 }}>
        {NAV_ITEMS.map(item => {
          const Icon = item.icon
          const selected = activePage === item.key
          return (
            <ListItemButton
              key={item.key}
              selected={selected}
              onClick={() => {
                onNavigate(item.key)
                if (isMobile) setMobileOpen(false)
              }}
              sx={{
                borderRadius: 999,
                mb: 0.65,
                py: 1.0,
                px: 1.75,
                border: selected ? '1px solid rgba(255, 255, 255, 0.95)' : '1px solid transparent',
                background: selected ? 'rgba(255, 255, 255, 0.85)' : 'transparent',
                boxShadow: selected
                  ? '0 6px 18px rgba(15, 23, 42, 0.05), inset 0 1px 1px rgba(255, 255, 255, 0.95)'
                  : 'none',
                '&.Mui-selected': {
                  backgroundColor: 'rgba(255, 255, 255, 0.85)',
                },
                '&.Mui-selected:hover': {
                  backgroundColor: 'rgba(255, 255, 255, 0.92)',
                },
                '&:hover': {
                  background: 'rgba(255, 255, 255, 0.5)',
                },
              }}
            >
              <ListItemIcon sx={{ minWidth: 34, color: selected ? '#0F172A' : '#64748B' }}>
                <Icon fontSize="small" />
              </ListItemIcon>
              <ListItemText
                primary={item.label}
                primaryTypographyProps={{
                  fontSize: '0.85rem',
                  fontWeight: selected ? 600 : 400,
                  color: selected ? '#0F172A' : '#334155',
                }}
              />
            </ListItemButton>
          )
        })}
      </List>

      <Box
        className="liquid-glass"
        sx={{
          mt: 'auto',
          p: 1.5,
          borderRadius: 3.5,
        }}
      >
        <Typography
          variant="caption"
          sx={{ color: '#64748B', display: 'block', mb: 0.75, letterSpacing: '0.06em', textTransform: 'uppercase', fontSize: '0.65rem' }}
        >
          System Status
        </Typography>
        <Chip
          size="small"
          icon={
            <Box
              sx={{
                width: 8,
                height: 8,
                borderRadius: '50%',
                backgroundColor: statusColor,
                ml: 0.75,
              }}
            />
          }
          label={statusLabel}
          sx={{
            color: statusColor,
            fontWeight: 600,
            fontSize: '0.74rem',
            backgroundColor: 'rgba(255, 255, 255, 0.82)',
          }}
        />
      </Box>
    </Box>
  )

  const currentLabel = NAV_ITEMS.find(n => n.key === activePage)?.label || 'Overview Dashboard'

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', position: 'relative' }}>
      {/* Ambient Grid & Drifting Pearlescent Blobs */}
      <div className="liquid-canvas-grid" />
      <div className="liquid-backdrop">
        <div className="pearl-blob pearl-blob-1" />
        <div className="pearl-blob pearl-blob-2" />
        <div className="pearl-blob pearl-blob-3" />
      </div>

      <AppBar
        position="fixed"
        elevation={0}
        className="liquid-glass"
        sx={{
          width: { md: `calc(100% - ${DRAWER_WIDTH + 32}px)` },
          ml: { md: `${DRAWER_WIDTH + 16}px` },
          mt: { md: 1.5 },
          mr: { md: 2 },
          borderRadius: { md: 999 },
          color: '#0F172A',
        }}
      >
        <Toolbar sx={{ justifyContent: 'space-between', minHeight: { xs: 56, md: 58 } }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
            {isMobile && (
              <IconButton color="inherit" edge="start" onClick={() => setMobileOpen(true)}>
                <MenuIcon />
              </IconButton>
            )}
            <Typography variant="subtitle1" sx={{ fontWeight: 500, color: '#0F172A' }}>
              {currentLabel}
            </Typography>
          </Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            {onBackToLanding && (
              <Chip
                size="small"
                label="3D City View"
                onClick={onBackToLanding}
                sx={{
                  cursor: 'pointer',
                  color: '#0F172A',
                  fontWeight: 500,
                  fontSize: '0.72rem',
                }}
              />
            )}
            <Chip
              size="small"
              icon={
                <Box
                  sx={{
                    width: 7,
                    height: 7,
                    borderRadius: '50%',
                    backgroundColor: statusColor,
                    ml: 0.75,
                  }}
                />
              }
              label={statusLabel}
              sx={{
                color: statusColor,
                fontWeight: 600,
                fontSize: '0.72rem',
              }}
            />
          </Box>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { md: DRAWER_WIDTH }, flexShrink: { md: 0 }, zIndex: 2 }}>
        <Drawer
          variant={isMobile ? 'temporary' : 'permanent'}
          open={isMobile ? mobileOpen : true}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{
            '& .MuiDrawer-paper': {
              width: DRAWER_WIDTH,
              boxSizing: 'border-box',
              background: 'rgba(255, 255, 255, var(--glass-opacity))',
              backdropFilter: 'blur(var(--glass-blur)) saturate(120%)',
              WebkitBackdropFilter: 'blur(var(--glass-blur)) saturate(120%)',
              borderRight: '1px solid rgba(255, 255, 255, 0.8)',
              boxShadow: '6px 0 28px rgba(15, 23, 42, 0.04)',
            },
          }}
        >
          {drawerContent}
        </Drawer>
      </Box>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          width: { md: `calc(100% - ${DRAWER_WIDTH}px)` },
          p: { xs: 2, sm: 3 },
          mt: { xs: '64px', md: '78px' },
          pb: '96px',
          position: 'relative',
          zIndex: 1,
        }}
      >
        {children}
      </Box>

      <LiquidGlassDock />
    </Box>
  )
}
