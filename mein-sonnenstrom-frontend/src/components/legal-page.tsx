import { useQuery } from '@tanstack/react-query'
import { createElement } from 'react'
import Markdown, { type Components, type ExtraProps } from 'react-markdown'

// The legal texts (Impressum, Datenschutzerklärung) are Markdown files under
// /legal/: the repository holds placeholders, a deployment mounts the
// operator's texts over them, so they change without a new image.
// react-markdown renders no raw HTML, so a text cannot inject markup.

export type LegalText = 'impressum' | 'datenschutz'

async function fetchText(name: LegalText): Promise<string> {
  const response = await fetch(`/legal/${name}.md`, { cache: 'no-cache' })
  // nginx answers 404 for a missing file; a dev server may fall back to
  // index.html, which must not be shown as text
  const type = response.headers.get('content-type') ?? ''
  if (!response.ok || type.includes('text/html')) {
    throw new Error(`/legal/${name}.md: ${response.status}`)
  }
  return response.text()
}

const classes = {
  h1: 'text-2xl font-bold',
  h2: 'pt-2 text-lg font-semibold',
  h3: 'font-semibold',
  a: 'font-medium underline',
  ul: 'list-disc space-y-1 pl-6',
  ol: 'list-decimal space-y-1 pl-6',
  code: 'rounded bg-muted px-1 text-sm',
}

// the elements above with their classes; react-markdown also passes the
// syntax tree node, which must not reach the DOM as an attribute
const components = Object.fromEntries(
  Object.entries(classes).map(([tag, className]) => [
    tag,
    (props: ExtraProps & Record<string, unknown>) => {
      const rest = { ...props }
      delete rest.node
      return createElement(tag, { ...rest, className })
    },
  ]),
) as Components

export function LegalPage({ name }: { name: LegalText }) {
  const { data, isPending, isError } = useQuery({
    queryKey: ['legal', name],
    queryFn: () => fetchText(name),
    retry: false,
  })
  if (isPending) return <p className="text-muted-foreground">Lade …</p>
  if (isError) {
    return <p className="text-destructive">Der Text ist gerade nicht verfügbar.</p>
  }
  return (
    <article className="max-w-2xl space-y-3 break-words">
      <Markdown components={components}>{data}</Markdown>
    </article>
  )
}
