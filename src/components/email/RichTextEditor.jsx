import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import { EditorContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Underline from '@tiptap/extension-underline';
import TextAlign from '@tiptap/extension-text-align';
import Link from '@tiptap/extension-link';
import { FontSize, TextStyle } from '@tiptap/extension-text-style';
import Color from '@tiptap/extension-color';
import Highlight from '@tiptap/extension-highlight';
import FontFamily from '@tiptap/extension-font-family';
import Placeholder from '@tiptap/extension-placeholder';
import CharacterCount from '@tiptap/extension-character-count';
import IndentExtension from '@/components/email/indentExtension';
import EditorToolbar from '@/components/email/EditorToolbar';
import { sanitizeEmailHtml } from '@/utils/sanitizeEmailContent';
import { cn } from '@/utils/cn';

/**
 * Production TipTap v3 rich text email editor with full formatting toolbar,
 * keyboard shortcuts, safe HTML sanitization, live word/character counts,
 * and imperative insertion/replacement controls for Phase 10 AI generation.
 */
const RichTextEditor = forwardRef(function RichTextEditor(
  {
    value = '',
    onChange,
    placeholder = 'Write your email message...',
    disabled = false,
    expanded = false,
    draftKey = 'new',
  },
  ref,
) {
  const lastEmittedHtmlRef = useRef(value || '');

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [1, 2, 3] },
        link: false,
        underline: false,
      }),
      Underline,
      TextStyle,
      FontSize,
      Color,
      FontFamily,
      Highlight.configure({ multicolor: true }),
      TextAlign.configure({
        types: ['heading', 'paragraph'],
      }),
      Link.configure({
        openOnClick: false,
        autolink: true,
        linkOnPaste: true,
        protocols: ['http', 'https', 'mailto'],
        HTMLAttributes: {
          target: '_blank',
          rel: 'noopener noreferrer',
        },
      }),
      Placeholder.configure({
        placeholder,
      }),
      CharacterCount,
      IndentExtension,
    ],
    content: sanitizeEmailHtml(value || ''),
    editable: !disabled,
    editorProps: {
      attributes: {
        role: 'textbox',
        'aria-multiline': 'true',
        'aria-label': 'Email body editor',
        class: cn(
          'mg-email-content w-full px-4 py-3.5 focus:outline-none',
          expanded ? 'min-h-[380px]' : 'min-h-[240px]',
        ),
      },
    },
    onUpdate: ({ editor: instance }) => {
      const html = sanitizeEmailHtml(instance.getHTML());
      const text = instance.getText({ blockSeparator: '\n' }).trim();
      const wordCount = instance.storage.characterCount?.words?.() ?? 0;
      const characterCount = instance.storage.characterCount?.characters?.() ?? text.length;

      lastEmittedHtmlRef.current = html;
      onChange?.({
        html,
        text,
        wordCount,
        characterCount,
      });
    },
  });

  useImperativeHandle(
    ref,
    () => ({
      replaceContent(rawHtml) {
        const sanitized = sanitizeEmailHtml(rawHtml || '');
        if (!editor) return false;
        editor.commands.setContent(sanitized, { emitUpdate: true });
        editor.commands.focus('end', { scrollIntoView: false });
        return true;
      },
      insertAtCursor(rawHtml) {
        const sanitized = sanitizeEmailHtml(rawHtml || '');
        if (!editor || !sanitized) return false;
        editor.chain().focus(undefined, { scrollIntoView: false }).insertContent(sanitized).run();
        return true;
      },
      getSelectionInfo() {
        if (!editor) {
          return { from: 0, to: 0, text: '', hasSelection: false };
        }
        const { from, to } = editor.state.selection;
        if (from === to) {
          return { from, to, text: '', hasSelection: false };
        }
        const selectedText = editor.state.doc.textBetween(from, to, '\n').trim();
        return {
          from,
          to,
          text: selectedText,
          hasSelection: Boolean(selectedText),
        };
      },
      replaceSelection(rawHtml, savedRange = null) {
        if (!editor) return false;
        const sanitized = sanitizeEmailHtml(rawHtml || '');
        if (!sanitized) return false;
        const range = savedRange && typeof savedRange.from === 'number' && typeof savedRange.to === 'number'
          ? savedRange
          : { from: editor.state.selection.from, to: editor.state.selection.to };

        const docSize = editor.state.doc.content.size;
        const safeFrom = Math.max(0, Math.min(range.from, docSize));
        const safeTo = Math.max(safeFrom, Math.min(range.to, docSize));
        if (safeFrom === safeTo) {
          return false;
        }

        // If replacement is a single <p>...</p> inside an inline selection, unwrap outer <p>
        // so surrounding text in the same paragraph stays inline cleanly.
        let contentToInsert = sanitized;
        const singleParagraphMatch = sanitized.match(/^<p>([\s\S]*?)<\/p>$/i);
        if (singleParagraphMatch && !singleParagraphMatch[1].includes('<p>')) {
          contentToInsert = singleParagraphMatch[1];
        }

        editor
          .chain()
          .focus(undefined, { scrollIntoView: false })
          .insertContentAt({ from: safeFrom, to: safeTo }, contentToInsert)
          .run();
        return true;
      },
      focus() {
        editor?.commands?.focus?.(undefined, { scrollIntoView: false });
      },
    }),
    [editor],
  );

  // Keep editable state synced when disabled toggles
  useEffect(() => {
    if (editor) {
      editor.setEditable(!disabled);
    }
  }, [editor, disabled]);

  // Synchronize external content when switching between drafts
  useEffect(() => {
    if (!editor) return;
    const sanitized = sanitizeEmailHtml(value || '');
    if (sanitized !== lastEmittedHtmlRef.current) {
      lastEmittedHtmlRef.current = sanitized;
      editor.commands.setContent(sanitized || '', { emitUpdate: false });
    }
  }, [editor, draftKey, value]);

  const wordCount = editor?.storage?.characterCount?.words?.() ?? 0;
  const characterCount = editor?.storage?.characterCount?.characters?.() ?? 0;

  return (
    <div className="flex flex-col overflow-hidden bg-[var(--color-surface)]">
      <EditorToolbar editor={editor} disabled={disabled} />

      <div
        className={cn(
          'mg-scroll-region overflow-y-auto bg-[var(--color-surface)]',
          expanded ? 'max-h-[58vh]' : 'max-h-[380px]',
        )}
      >
        <EditorContent editor={editor} />
      </div>

      {/* Footer status bar: word/character count & keyboard hint */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-1.5 text-[11px] text-[var(--color-text-muted)]">
        <div className="flex items-center gap-2 tabular-nums">
          <span data-testid="editor-word-count">
            {wordCount} {wordCount === 1 ? 'word' : 'words'}
          </span>
          <span aria-hidden="true">·</span>
          <span data-testid="editor-char-count">
            {characterCount} {characterCount === 1 ? 'character' : 'characters'}
          </span>
        </div>
        <span className="hidden sm:inline">
          Ctrl/Cmd + B, I, U, Z · Tab / Shift+Tab to indent
        </span>
      </div>
    </div>
  );
});

export default RichTextEditor;
