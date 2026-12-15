import { useState } from 'react'
import { Theme } from '@astryxdesign/core/theme'
import { themes, defaultThemeSlug } from './astryx-themes'
import { FirstScreen } from './FirstScreen'
import { StyleDemo } from './StyleDemo'
import './first-screen.css'

type View = 'home' | 'dispatch' | 'orders'

export default function App() {
  const [view, setView] = useState<View>('home')

  if (view === 'home') {
    return (
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <FirstScreen
          onEnterDispatch={() => setView('dispatch')}
          onEnterOrders={() => setView('orders')}
        />
      </Theme>
    )
  }

  return (
    <StyleDemo
      initialSurface={view === 'dispatch' ? 'dispatch' : 'ops'}
      onBackHome={() => setView('home')}
    />
  )
}
