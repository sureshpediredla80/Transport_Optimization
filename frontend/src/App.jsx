import React, { useState } from 'react'
import { CssBaseline, ThemeProvider } from '@mui/material'
import { theme } from './theme'
import AppShell from './layout/AppShell'
import OverviewPage from './pages/OverviewPage'
import ForecastingPage from './pages/ForecastingPage'
import FleetAllocationPage from './pages/FleetAllocationPage'
import RoutesPage from './pages/RoutesPage'
import BusesPage from './pages/BusesPage'
import MapPage from './pages/MapPage'
import SimulationPage from './pages/SimulationPage'
import AnalyticsPage from './pages/AnalyticsPage'

const PAGES = {
  overview: OverviewPage,
  forecasting: ForecastingPage,
  allocation: FleetAllocationPage,
  routes: RoutesPage,
  buses: BusesPage,
  map: MapPage,
  simulation: SimulationPage,
  analytics: AnalyticsPage,
}

export default function App() {
  const [activePage, setActivePage] = useState('overview')
  const ActiveComponent = PAGES[activePage] || OverviewPage

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AppShell activePage={activePage} onNavigate={setActivePage}>
        <ActiveComponent />
      </AppShell>
    </ThemeProvider>
  )
}
