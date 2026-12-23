import React from 'react'
import { Alert, Box, Button, CircularProgress, Typography } from '@mui/material'
import RefreshIcon from '@mui/icons-material/Refresh'

export function PageHeader({ title, subtitle, action }) {
  return (
    <Box
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 2,
        mb: 3,
      }}
    >
      <Box>
        <Typography variant="h5" sx={{ color: 'text.primary' }}>
          {title}
        </Typography>
        {subtitle && (
          <Typography variant="body2" sx={{ color: 'text.secondary', mt: 0.4 }}>
            {subtitle}
          </Typography>
        )}
      </Box>
      {action && <Box sx={{ display: 'flex', gap: 1.25, flexWrap: 'wrap' }}>{action}</Box>}
    </Box>
  )
}

export function LoadingState({ message = 'Loading live transport data...' }) {
  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        minHeight: 260,
        gap: 2,
      }}
    >
      <CircularProgress size={36} color="primary" />
      <Typography variant="body2" color="text.secondary">
        {message}
      </Typography>
    </Box>
  )
}

export function ErrorBanner({ error, onRetry }) {
  if (!error) return null
  return (
    <Alert
      severity="error"
      variant="outlined"
      sx={{
        mb: 2.5,
        background: 'rgba(254, 242, 242, 0.85)',
        backdropFilter: 'blur(12px)',
        borderColor: 'rgba(248, 113, 113, 0.5)',
      }}
      action={
        onRetry && (
          <Button color="inherit" size="small" startIcon={<RefreshIcon />} onClick={onRetry}>
            Retry
          </Button>
        )
      }
    >
      {error}
    </Alert>
  )
}
