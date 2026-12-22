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

export default function AppShell({ activePage, onNavigate, children }) {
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

  const drawerContent = (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%', p: 2 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, px: 1, py: 1.5, mb: 2 }}>
        <Box
          sx={{
            width: 38,
            height: 38,
            borderRadius: 2.5,
            background: 'linear-gradient(135deg, #0284c7, #6366f1)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 4px 16px rgba(56, 189, 248, 0.35)',
          }}
        >
          <DirectionsBusIcon sx={{ color: '#fff', fontSize: 20 }} />
        </Box>
        <Box>
          <Typography variant="subtitle1" sx={{ fontWeight: 800, lineHeight: 1.1, letterSpacing: '-0.02em' }}>
            SMART TRANSIT
          </Typography>
          <Typography variant="caption" sx={{ color: 'text.secondary', fontSize: '0.68rem' }}>
            AI Fleet &amp; Demand Optimizer
          </Typography>
        </Box>
      </Box>

      <Typography
        variant="caption"
        sx={{ px: 1.5, mb: 1, color: 'text.secondary', fontWeight: 700, letterSpacing: '0.09em', fontSize: '0.65rem' }}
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
                borderRadius: 2.5,
                mb: 0.5,
                py: 1.05,
                px: 1.5,
                border: selected ? '1px solid rgba(56, 189, 248, 0.35)' : '1px solid transparent',
                background: selected
                  ? 'linear-gradient(90deg, rgba(56,189,248,0.18), rgba(99,102,241,0.12))'
                  : 'transparent',
                '&:hover': {
                  background: 'rgba(148, 163, 184, 0.08)',
                },
              }}
            >
              <ListItemIcon sx={{ minWidth: 36, color: selected ? 'primary.main' : 'text.secondary' }}>
                <Icon fontSize="small" />
              </ListItemIcon>
              <ListItemText
                primary={item.label}
                primaryTypographyProps={{
                  fontSize: '0.86rem',
                  fontWeight: selected ? 700 : 500,
                  color: selected ? 'text.primary' : 'text.secondary',
                }}
              />
            </ListItemButton>
          )
        })}
      </List>

      <Box
        sx={{
          mt: 'auto',
          p: 1.5,
          borderRadius: 2.5,
          background: 'rgba(15, 23, 42, 0.7)',
          border: '1px solid rgba(148, 163, 184, 0.14)',
        }}
      >
        <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mb: 0.5 }}>
          Backend API Status
        </Typography>
        <Chip
          size="small"
          label={apiStatus === 'online' ? 'FastAPI Connected' : apiStatus === 'offline' ? 'Backend Offline' : 'Checking...'}
          color={apiStatus === 'online' ? 'success' : apiStatus === 'offline' ? 'error' : 'default'}
          variant="outlined"
          sx={{ fontWeight: 600, fontSize: '0.72rem' }}
        />
      </Box>
    </Box>
  )

  const currentLabel = NAV_ITEMS.find(n => n.key === activePage)?.label || 'Overview Dashboard'

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <AppBar
        position="fixed"
        elevation={0}
        sx={{
          width: { md: `calc(100% - ${DRAWER_WIDTH}px)` },
          ml: { md: `${DRAWER_WIDTH}px` },
          background: 'rgba(6, 11, 24, 0.65)',
          backdropFilter: 'blur(18px)',
          WebkitBackdropFilter: 'blur(18px)',
          borderBottom: '1px solid rgba(148, 163, 184, 0.14)',
          borderTop: 'none',
          borderLeft: 'none',
          borderRight: 'none',
        }}
      >
        <Toolbar sx={{ justifyContent: 'space-between' }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
            {isMobile && (
              <IconButton color="inherit" edge="start" onClick={() => setMobileOpen(true)}>
                <MenuIcon />
              </IconButton>
            )}
            <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
              {currentLabel}
            </Typography>
          </Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Chip
              size="small"
              label="SQLite + Scikit-learn + OR-Tools"
              variant="outlined"
              sx={{
                display: { xs: 'none', sm: 'inline-flex' },
                borderColor: 'rgba(56, 189, 248, 0.3)',
                color: 'primary.light',
                fontSize: '0.72rem',
              }}
            />
          </Box>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { md: DRAWER_WIDTH }, flexShrink: { md: 0 } }}>
        <Drawer
          variant={isMobile ? 'temporary' : 'permanent'}
          open={isMobile ? mobileOpen : true}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{
            '& .MuiDrawer-paper': {
              width: DRAWER_WIDTH,
              boxSizing: 'border-box',
              background: 'rgba(8, 14, 30, 0.78)',
              backdropFilter: 'blur(20px)',
              WebkitBackdropFilter: 'blur(20px)',
              borderRight: '1px solid rgba(148, 163, 184, 0.14)',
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
          mt: '64px',
        }}
      >
        {children}
      </Box>
    </Box>
  )
}
