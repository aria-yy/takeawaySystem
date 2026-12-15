import { useState } from 'react'
import { Theme } from '@astryxdesign/core/theme'
import { themes, type ThemeSlug } from './astryx-themes'
import { FirstScreen } from './FirstScreen'
import { StyleDemo } from './StyleDemo'
import { DEFAULT_COMPARE_THEME } from './themeOptions'
import './first-screen.css'

type View = 'home' | 'dispatch' | 'orders'

export default function App() {
  const [view, setView] = useState<View>('home')
  const [themeSlug, setThemeSlug] = useState<ThemeSlug>(DEFAULT_COMPARE_THEME)

  if (view === 'home') {
    return (
      <Theme theme={themes[themeSlug]} mode="light">
        <FirstScreen
          themeSlug={themeSlug}
          onThemeChange={setThemeSlug}
          onEnterDispatch={() => setView('dispatch')}
          onEnterOrders={() => setView('orders')}
        />
      </Theme>
    )
  }

  return (
    <StyleDemo
      themeSlug={themeSlug}
      initialSurface={view === 'dispatch' ? 'dispatch' : 'ops'}
      onBackHome={() => setView('home')}
    />
  )
}
