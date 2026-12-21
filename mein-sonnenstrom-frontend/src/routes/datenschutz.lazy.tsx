import { createLazyFileRoute } from '@tanstack/react-router'
import { LegalPage } from '@/components/legal-page'

// lazy: the Markdown renderer loads only with this page
export const Route = createLazyFileRoute('/datenschutz')({
  component: () => <LegalPage name="datenschutz" />,
})
