import { createFileRoute } from '@tanstack/react-router'
import { MeineAnlage } from '@/components/meine-anlage-page'

export const Route = createFileRoute('/meine-anlage')({
  component: MeineAnlage,
})
