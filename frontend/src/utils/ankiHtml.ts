/**
 * Helpers for showing Anki card HTML rendered by the backend (`rendered.front_html/back_html`).
 *
 * - sanitizeCardHtml(): DOMPurify pass before `v-html`.
 * - handleAnkiHtmlClick(): delegated click handler for collapsible {{hint:...}} links.
 */
import DOMPurify from 'dompurify';

export function sanitizeCardHtml(html: string | null | undefined): string {
  if (!html) return '';
  return DOMPurify.sanitize(html, {
    ADD_TAGS: ['rb'],
    FORBID_TAGS: ['style', 'form'],
  });
}

export function handleAnkiHtmlClick(event: MouseEvent): void {
  const target = event.target as HTMLElement | null;
  if (!target) return;

  const hintLink = target.closest<HTMLElement>('[data-hint-target]');
  if (hintLink) {
    event.preventDefault();
    event.stopPropagation();
    const container = hintLink.closest('.anki-hint-container') ?? document;
    const body = container.querySelector<HTMLElement>(`#${CSS.escape(hintLink.dataset.hintTarget || '')}`);
    if (body) body.style.display = 'block';
    hintLink.style.display = 'none';
  }
}
