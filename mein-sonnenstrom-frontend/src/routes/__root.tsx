import { createRootRoute, Link, Outlet } from '@tanstack/react-router'
import { Sun } from 'lucide-react'
import { Account } from '@/components/account'

export const Route = createRootRoute({
  component: () => (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <nav className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b p-4">
        <Link to="/" className="flex items-center gap-2 font-semibold">
          <Sun className="size-5 text-amber-500" aria-hidden="true" />
          meinSonnenstrom
        </Link>
        <Link to="/meine-anlage" className="font-medium hover:underline [&.active]:text-amber-600">
          Meine Anlage
        </Link>
        <div className="ml-auto">
          <Account />
        </div>
      </nav>

      <main className="flex-1 p-4">
        <Outlet />
      </main>

      <footer className="flex gap-4 border-t p-4 text-sm text-muted-foreground">
        <Link to="/impressum" className="hover:underline [&.active]:text-foreground">
          Impressum
        </Link>
        <Link to="/datenschutz" className="hover:underline [&.active]:text-foreground">
          Datenschutz
        </Link>
      </footer>
    </div>
  ),
})
