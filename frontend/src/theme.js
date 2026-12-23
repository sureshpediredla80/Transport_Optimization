import { createTheme } from '@mui/material/styles'

export const GLASS_CARD_SX = {
  background: 'rgba(255, 255, 255, var(--glass-opacity))',
  backdropFilter: 'blur(var(--glass-blur)) saturate(120%)',
  WebkitBackdropFilter: 'blur(var(--glass-blur)) saturate(120%)',
  border: '1px solid rgba(255, 255, 255, 0.8)',
  boxShadow:
    '0 12px 36px rgba(15, 23, 42, 0.05), 0 2px 8px rgba(15, 23, 42, 0.03), inset 0 1px 1px rgba(255, 255, 255, 0.95), inset 0 -1px 1px rgba(255, 255, 255, 0.4)',
  borderRadius: 4,
}

export const TOOLTIP_STYLE = {
  backgroundColor: 'rgba(255, 255, 255, 0.92)',
  backdropFilter: 'blur(16px)',
  border: '1px solid rgba(255, 255, 255, 0.95)',
  borderRadius: 12,
  color: '#0F172A',
  boxShadow: '0 10px 28px rgba(15, 23, 42, 0.08)',
}

export const theme = createTheme({
  palette: {
    mode: 'light',
    primary: {
      main: '#0F172A', // Deep Obsidian Slate
      light: '#334155',
      dark: '#0F172A',
      contrastText: '#FFFFFF', // Pure Snow
    },
    secondary: {
      main: '#334155', // Cool Graphite
    },
    success: {
      main: '#059669', // Sage Pine
    },
    warning: {
      main: '#B45309', // Warm Bronze
    },
    error: {
      main: '#BE123C', // Muted Crimson
    },
    background: {
      default: '#f7f8fb',
      paper: 'rgba(255, 255, 255, 0.62)',
    },
    text: {
      primary: '#0F172A', // Deep Obsidian Slate
      secondary: '#64748B', // Muted Pewter
      disabled: '#94A3B8', // Silver Mist
    },
  },
  typography: {
    fontFamily: "'Inter', system-ui, -apple-system, sans-serif",
    h4: { fontWeight: 300, letterSpacing: '-0.03em', color: '#0F172A' },
    h5: { fontWeight: 400, letterSpacing: '-0.02em', color: '#0F172A' },
    h6: { fontWeight: 500, letterSpacing: '-0.01em', color: '#0F172A' },
    subtitle1: { fontWeight: 500, color: '#0F172A' },
    body2: { color: '#334155' },
    caption: { color: '#64748B' },
  },
  shape: {
    borderRadius: 16,
  },
  components: {
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          backgroundColor: 'rgba(255, 255, 255, var(--glass-opacity))',
          backdropFilter: 'blur(var(--glass-blur)) saturate(120%)',
          WebkitBackdropFilter: 'blur(var(--glass-blur)) saturate(120%)',
          border: '1px solid rgba(255, 255, 255, 0.8)',
          boxShadow:
            '0 12px 36px rgba(15, 23, 42, 0.05), inset 0 1px 1px rgba(255, 255, 255, 0.95), inset 0 -1px 1px rgba(255, 255, 255, 0.4)',
        },
      },
    },
    MuiCard: {
      defaultProps: {
        className: 'liquid-glass',
      },
      styleOverrides: {
        root: {
          backgroundImage: 'none',
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          textTransform: 'none',
          fontWeight: 500,
          borderRadius: 999,
          paddingLeft: 18,
          paddingRight: 18,
        },
        contained: {
          backgroundColor: '#0F172A',
          color: '#FFFFFF',
          boxShadow: '0 6px 18px rgba(15, 23, 42, 0.14)',
          '&:hover': {
            backgroundColor: '#1E293B',
            boxShadow: '0 8px 22px rgba(15, 23, 42, 0.2)',
          },
        },
        outlined: {
          backgroundColor: 'rgba(255, 255, 255, var(--glass-opacity))',
          backdropFilter: 'blur(var(--glass-blur))',
          color: '#0F172A',
          border: '1px solid rgba(255, 255, 255, 0.85)',
          boxShadow: '0 4px 12px rgba(15, 23, 42, 0.04), inset 0 1px 1px rgba(255, 255, 255, 0.95)',
          '&:hover': {
            backgroundColor: 'rgba(255, 255, 255, 0.85)',
            borderColor: '#FFFFFF',
          },
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          backgroundColor: 'rgba(255, 255, 255, 0.65)',
          backdropFilter: 'blur(12px)',
          borderRadius: 999,
          color: '#0F172A',
          '& input::placeholder': {
            color: '#94A3B8',
            opacity: 1,
          },
          '& .MuiOutlinedInput-notchedOutline': {
            borderColor: 'rgba(255, 255, 255, 0.9)',
          },
          '&:hover .MuiOutlinedInput-notchedOutline': {
            borderColor: 'rgba(148, 163, 184, 0.5)',
          },
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: {
          backgroundColor: 'rgba(255, 255, 255, 0.72)',
          border: '1px solid rgba(255, 255, 255, 0.9)',
          boxShadow: '0 2px 8px rgba(15, 23, 42, 0.04)',
          fontWeight: 500,
        },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        head: {
          color: '#64748B',
          textTransform: 'uppercase',
          fontSize: '0.7rem',
          letterSpacing: '0.06em',
          fontWeight: 600,
        },
        root: {
          color: '#334155',
          borderColor: 'rgba(203, 213, 225, 0.4)',
        },
      },
    },
  },
})
