import DOMPurify from 'dompurify';

const ALLOWED_TAGS = [
  'p',
  'br',
  'div',
  'span',
  'strong',
  'b',
  'em',
  'i',
  'u',
  's',
  'del',
  'mark',
  'h1',
  'h2',
  'h3',
  'h4',
  'ul',
  'ol',
  'li',
  'blockquote',
  'hr',
  'a',
  'pre',
  'code',
];

const ALLOWED_ATTR = ['href', 'target', 'rel', 'style', 'data-indent', 'data-color'];

const ALLOWED_STYLE_PROPERTIES = new Set([
  'color',
  'background-color',
  'font-size',
  'font-family',
  'text-align',
  'margin-left',
]);

const UNSAFE_STYLE_PATTERN = /url\s*\(|expression\s*\(|javascript:|vbscript:|@import|-moz-binding/i;
const SAFE_URL_PROTOCOLS = new Set(['http:', 'https:', 'mailto:']);

let hookRegistered = false;

function sanitizeInlineStyle(rawStyle = '') {
  if (!rawStyle || UNSAFE_STYLE_PATTERN.test(rawStyle)) {
    return '';
  }
  const safeDeclarations = [];
  for (const declaration of rawStyle.split(';')) {
    const colonIdx = declaration.indexOf(':');
    if (colonIdx === -1) continue;
    const prop = declaration.slice(0, colonIdx).trim().toLowerCase();
    const value = declaration.slice(colonIdx + 1).trim();
    if (!ALLOWED_STYLE_PROPERTIES.has(prop) || !value || UNSAFE_STYLE_PATTERN.test(value)) {
      continue;
    }
    safeDeclarations.push(`${prop}: ${value}`);
  }
  return safeDeclarations.join('; ');
}

function ensureDomPurifyHooks() {
  if (hookRegistered || typeof DOMPurify?.addHook !== 'function') {
    return;
  }

  DOMPurify.addHook('afterSanitizeAttributes', (node) => {
    if (node.tagName === 'A') {
      const href = node.getAttribute('href') || '';
      try {
        const parsed = new URL(href, 'https://mailgenius.invalid');
        if (!SAFE_URL_PROTOCOLS.has(parsed.protocol)) {
          node.removeAttribute('href');
        } else {
          node.setAttribute('target', '_blank');
          node.setAttribute('rel', 'noopener noreferrer');
        }
      } catch {
        node.removeAttribute('href');
      }
    }

    if (node.hasAttribute('style')) {
      const cleanedStyle = sanitizeInlineStyle(node.getAttribute('style') || '');
      if (cleanedStyle) {
        node.setAttribute('style', cleanedStyle);
      } else {
        node.removeAttribute('style');
      }
    }
  });

  hookRegistered = true;
}

/**
 * Sanitize email HTML strictly before rendering in preview or saving.
 * Blocks scripts, iframes, SVGs, event handlers, javascript:/data: links, and unsafe CSS.
 */
export function sanitizeEmailHtml(rawHtml = '') {
  if (!rawHtml || typeof rawHtml !== 'string') {
    return '';
  }
  ensureDomPurifyHooks();
  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS,
    ALLOWED_ATTR,
    ALLOW_DATA_ATTR: false,
    FORBID_TAGS: ['script', 'style', 'iframe', 'object', 'embed', 'svg', 'form', 'input'],
    FORBID_ATTR: ['onerror', 'onload', 'onclick', 'onmouseover', 'onfocus'],
  });
}

/**
 * Extract readable plain text from sanitized HTML without executing scripts.
 */
export function extractPlainText(html = '') {
  if (!html || typeof html !== 'string') {
    return '';
  }
  if (typeof document !== 'undefined') {
    const clean = sanitizeEmailHtml(html);
    const container = document.createElement('div');
    container.innerHTML = clean;
    return (container.textContent || container.innerText || '')
      .replace(/\u00a0/g, ' ')
      .replace(/\s+\n/g, '\n')
      .trim();
  }
  return html
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function countWordsAndChars(text = '') {
  const normalized = String(text || '').trim();
  const characterCount = normalized.length;
  const wordCount = normalized ? normalized.split(/\s+/).filter(Boolean).length : 0;
  return { wordCount, characterCount };
}

export function isEmptyEmailHtml(html = '') {
  return extractPlainText(html).length === 0;
}
