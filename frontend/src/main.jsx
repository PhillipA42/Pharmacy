import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'
import './app-data.css'
import './owner-pharmacy-setup.css'
import './logout.css'
import './portal.css'
import './workspace-module.css'
import './commerce.css'
import './store-flows.css'
import './storefront-shop.css'
import './storefront-design.css'
import './homepage-sections.css'

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
