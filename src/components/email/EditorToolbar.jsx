import { useEffect, useRef, useState } from 'react';
import {
  AlignCenter,
  AlignJustify,
  AlignLeft,
  AlignRight,
  Bold,
  Eraser,
  Highlighter,
  Indent,
  Italic,
  Link2,
  List,
  ListOrdered,
  Minus,
  Outdent,
  Palette,
  Quote,
  Redo2,
  Strikethrough,
  Underline,
  Undo2,
  Unlink,
} from 'lucide-react';
import { cn } from '@/utils/cn';
import { Button } from '@/components/ui';
import { validateHyperlinkUrl } from '@/utils/emailValidation';

const FONT_FAMILIES = [
  { label: 'Default Sans', value: '' },
  { label: 'Inter', value: 'Inter, system-ui, sans-serif' },
  { label: 'Arial', value: 'Arial, Helvetica, sans-serif' },
  { label: 'Georgia', value: 'Georgia, serif' },
  { label: 'Times New Roman', value: '"Times New Roman", Times, serif' },
  { label: 'Monospace', value: '"JetBrains Mono", monospace' },
];

const FONT_SIZES = [
  { label: 'Default', value: '' },
  { label: '12px', value: '12px' },
  { label: '14px', value: '14px' },
  { label: '16px', value: '16px' },
  { label: '18px', value: '18px' },
  { label: '20px', value: '20px' },
  { label: '24px', value: '24px' },
];

const TEXT_COLORS = [
  { label: 'Default', value: '' },
  { label: 'Slate', value: '#1e293b' },
  { label: 'Muted', value: '#64748b' },
  { label: 'Indigo', value: '#4f46e5' },
  { label: 'Blue', value: '#2563eb' },
  { label: 'Emerald', value: '#059669' },
  { label: 'Amber', value: '#d97706' },
  { label: 'Crimson', value: '#dc2626' },
];

const HIGHLIGHT_COLORS = [
  { label: 'None', value: '' },
  { label: 'Yellow', value: '#fef08a' },
  { label: 'Mint', value: '#bbf7d0' },
  { label: 'Sky', value: '#bae6fd' },
  { label: 'Lavender', value: '#e9d5ff' },
  { label: 'Rose', value: '#fecdd3' },
];

function ToolbarButton({
  onClick,
  active = false,
  disabled = false,
  label,
  shortcut = '',
  children,
}) {
  const title = shortcut ? `${label} (${shortcut})` : label;
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={title}
      aria-label={label}
      aria-pressed={active}
      className={cn(
        'inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] transition-colors',
        active
          ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
          : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
        disabled && 'pointer-events-none opacity-40',
      )}
    >
      {children}
    </button>
  );
}

function ToolbarDivider() {
  return <span aria-hidden="true" className="mx-1 h-4 w-px bg-[var(--color-border)]" />;
}

/**
 * Full-featured formatting toolbar for the Phase 08 TipTap rich text email editor.
 */
export default function EditorToolbar({ editor, disabled = false }) {
  const [openPopover, setOpenPopover] = useState(null); // 'textColor' | 'highlight' | 'link' | null
  const [linkUrl, setLinkUrl] = useState('');
  const [linkError, setLinkError] = useState('');
  const toolbarRef = useRef(null);

  useEffect(() => {
    if (!openPopover) return undefined;
    const handleOutside = (event) => {
      if (toolbarRef.current && !toolbarRef.current.contains(event.target)) {
        setOpenPopover(null);
        setLinkError('');
      }
    };
    const handleEsc = (event) => {
      if (event.key === 'Escape') {
        setOpenPopover(null);
        setLinkError('');
      }
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, [openPopover]);

  if (!editor) {
    return null;
  }

  const currentBlockType = editor.isActive('heading', { level: 1 })
    ? 'h1'
    : editor.isActive('heading', { level: 2 })
      ? 'h2'
      : editor.isActive('heading', { level: 3 })
        ? 'h3'
        : 'p';

  const currentFontFamily = editor.getAttributes('textStyle')?.fontFamily || '';
  const currentFontSize = editor.getAttributes('textStyle')?.fontSize || '';
  const currentTextColor = editor.getAttributes('textStyle')?.color || '';
  const currentHighlight = editor.getAttributes('highlight')?.color || '';
  const isLinkActive = editor.isActive('link');

  const handleBlockChange = (event) => {
    const val = event.target.value;
    if (val === 'p') {
      editor.chain().focus().setParagraph().run();
    } else if (val === 'h1') {
      editor.chain().focus().setHeading({ level: 1 }).run();
    } else if (val === 'h2') {
      editor.chain().focus().setHeading({ level: 2 }).run();
    } else if (val === 'h3') {
      editor.chain().focus().setHeading({ level: 3 }).run();
    }
  };

  const handleFontFamilyChange = (event) => {
    const val = event.target.value;
    if (!val) {
      editor.chain().focus().unsetFontFamily().run();
    } else {
      editor.chain().focus().setFontFamily(val).run();
    }
  };

  const handleFontSizeChange = (event) => {
    const val = event.target.value;
    if (!val) {
      editor.chain().focus().unsetFontSize().run();
    } else {
      editor.chain().focus().setFontSize(val).run();
    }
  };

  const handleOpenLinkPopover = () => {
    if (openPopover === 'link') {
      setOpenPopover(null);
      setLinkError('');
      return;
    }
    const existingHref = editor.getAttributes('link')?.href || '';
    setLinkUrl(existingHref);
    setLinkError('');
    setOpenPopover('link');
  };

  const handleApplyLink = (event) => {
    event.preventDefault();
    const { valid, url, error } = validateHyperlinkUrl(linkUrl);
    if (!valid) {
      setLinkError(error);
      return;
    }

    if (editor.state.selection.empty && !isLinkActive) {
      editor
        .chain()
        .focus()
        .insertContent(`<a href="${url}" target="_blank" rel="noopener noreferrer">${url}</a> `)
        .run();
    } else {
      editor.chain().focus().extendMarkRange('link').setLink({ href: url }).run();
    }
    setOpenPopover(null);
    setLinkError('');
  };

  const handleRemoveLink = () => {
    editor.chain().focus().extendMarkRange('link').unsetLink().run();
    setOpenPopover(null);
    setLinkError('');
  };

  const selectBaseClass =
    'h-7 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-1.5 text-xs text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none disabled:opacity-50';

  return (
    <div
      ref={toolbarRef}
      role="toolbar"
      aria-label="Email formatting toolbar"
      className="relative flex flex-wrap items-center gap-0.5 border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2.5 py-1.5"
    >
      {/* Undo / Redo */}
      <ToolbarButton
        label="Undo"
        shortcut="Ctrl+Z"
        disabled={disabled || !editor.can().chain().focus().undo().run()}
        onClick={() => editor.chain().focus().undo().run()}
      >
        <Undo2 className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Redo"
        shortcut="Ctrl+Y"
        disabled={disabled || !editor.can().chain().focus().redo().run()}
        onClick={() => editor.chain().focus().redo().run()}
      >
        <Redo2 className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>

      <ToolbarDivider />

      {/* Block type / Font family / Font size */}
      <select
        aria-label="Text style"
        value={currentBlockType}
        onChange={handleBlockChange}
        disabled={disabled}
        className={cn(selectBaseClass, 'w-[104px]')}
      >
        <option value="p">Paragraph</option>
        <option value="h1">Heading 1</option>
        <option value="h2">Heading 2</option>
        <option value="h3">Heading 3</option>
      </select>

      <select
        aria-label="Font family"
        value={currentFontFamily}
        onChange={handleFontFamilyChange}
        disabled={disabled}
        className={cn(selectBaseClass, 'hidden w-[112px] sm:inline-block')}
      >
        {FONT_FAMILIES.map((item) => (
          <option key={item.label} value={item.value}>
            {item.label}
          </option>
        ))}
      </select>

      <select
        aria-label="Font size"
        value={currentFontSize}
        onChange={handleFontSizeChange}
        disabled={disabled}
        className={cn(selectBaseClass, 'w-[76px]')}
      >
        {FONT_SIZES.map((item) => (
          <option key={item.label} value={item.value}>
            {item.label}
          </option>
        ))}
      </select>

      <ToolbarDivider />

      {/* Inline styles */}
      <ToolbarButton
        label="Bold"
        shortcut="Ctrl+B"
        active={editor.isActive('bold')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleBold().run()}
      >
        <Bold className="h-3.5 w-3.5" strokeWidth={2} />
      </ToolbarButton>
      <ToolbarButton
        label="Italic"
        shortcut="Ctrl+I"
        active={editor.isActive('italic')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleItalic().run()}
      >
        <Italic className="h-3.5 w-3.5" strokeWidth={2} />
      </ToolbarButton>
      <ToolbarButton
        label="Underline"
        shortcut="Ctrl+U"
        active={editor.isActive('underline')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleUnderline().run()}
      >
        <Underline className="h-3.5 w-3.5" strokeWidth={2} />
      </ToolbarButton>
      <ToolbarButton
        label="Strikethrough"
        active={editor.isActive('strike')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleStrike().run()}
      >
        <Strikethrough className="h-3.5 w-3.5" strokeWidth={2} />
      </ToolbarButton>

      {/* Text color popover */}
      <div className="relative">
        <ToolbarButton
          label="Text color"
          active={openPopover === 'textColor' || Boolean(currentTextColor)}
          disabled={disabled}
          onClick={() => setOpenPopover((prev) => (prev === 'textColor' ? null : 'textColor'))}
        >
          <Palette className="h-3.5 w-3.5" strokeWidth={1.75} />
        </ToolbarButton>
        {openPopover === 'textColor' && (
          <div
            role="menu"
            aria-label="Text color palette"
            className="absolute left-0 top-9 z-30 w-44 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-elevated)] p-2 shadow-[var(--shadow-md)]"
          >
            <p className="mb-1.5 text-[11px] font-medium text-[var(--color-text-muted)]">
              Text color
            </p>
            <div className="grid grid-cols-4 gap-1.5">
              {TEXT_COLORS.map((swatch) => (
                <button
                  key={swatch.label}
                  type="button"
                  title={swatch.label}
                  aria-label={`Set text color ${swatch.label}`}
                  onClick={() => {
                    if (!swatch.value) {
                      editor.chain().focus().unsetColor().run();
                    } else {
                      editor.chain().focus().setColor(swatch.value).run();
                    }
                    setOpenPopover(null);
                  }}
                  className={cn(
                    'flex h-7 items-center justify-center rounded-[var(--radius-sm)] border text-[10px] font-semibold transition-transform hover:scale-105',
                    currentTextColor === swatch.value
                      ? 'border-[var(--color-primary)] ring-1 ring-[var(--color-primary)]'
                      : 'border-[var(--color-border)]',
                  )}
                  style={{
                    backgroundColor: swatch.value || 'var(--color-surface)',
                    color: swatch.value ? '#ffffff' : 'var(--color-text-secondary)',
                  }}
                >
                  {swatch.value ? 'A' : 'Auto'}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Highlight color popover */}
      <div className="relative">
        <ToolbarButton
          label="Highlight color"
          active={openPopover === 'highlight' || editor.isActive('highlight')}
          disabled={disabled}
          onClick={() => setOpenPopover((prev) => (prev === 'highlight' ? null : 'highlight'))}
        >
          <Highlighter className="h-3.5 w-3.5" strokeWidth={1.75} />
        </ToolbarButton>
        {openPopover === 'highlight' && (
          <div
            role="menu"
            aria-label="Highlight color palette"
            className="absolute left-0 top-9 z-30 w-44 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-elevated)] p-2 shadow-[var(--shadow-md)]"
          >
            <p className="mb-1.5 text-[11px] font-medium text-[var(--color-text-muted)]">
              Highlight
            </p>
            <div className="grid grid-cols-3 gap-1.5">
              {HIGHLIGHT_COLORS.map((swatch) => (
                <button
                  key={swatch.label}
                  type="button"
                  title={swatch.label}
                  aria-label={`Set highlight ${swatch.label}`}
                  onClick={() => {
                    if (!swatch.value) {
                      editor.chain().focus().unsetHighlight().run();
                    } else {
                      editor.chain().focus().setHighlight({ color: swatch.value }).run();
                    }
                    setOpenPopover(null);
                  }}
                  className={cn(
                    'flex h-7 items-center justify-center rounded-[var(--radius-sm)] border text-[10px] font-medium text-slate-800 transition-transform hover:scale-105',
                    currentHighlight === swatch.value
                      ? 'border-[var(--color-primary)] ring-1 ring-[var(--color-primary)]'
                      : 'border-[var(--color-border)]',
                  )}
                  style={{
                    backgroundColor: swatch.value || 'var(--color-surface)',
                    color: swatch.value ? '#0f172a' : 'var(--color-text-secondary)',
                  }}
                >
                  {swatch.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      <ToolbarDivider />

      {/* Alignment */}
      <ToolbarButton
        label="Align left"
        active={editor.isActive({ textAlign: 'left' })}
        disabled={disabled}
        onClick={() => editor.chain().focus().setTextAlign('left').run()}
      >
        <AlignLeft className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Align center"
        active={editor.isActive({ textAlign: 'center' })}
        disabled={disabled}
        onClick={() => editor.chain().focus().setTextAlign('center').run()}
      >
        <AlignCenter className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Align right"
        active={editor.isActive({ textAlign: 'right' })}
        disabled={disabled}
        onClick={() => editor.chain().focus().setTextAlign('right').run()}
      >
        <AlignRight className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Justify"
        active={editor.isActive({ textAlign: 'justify' })}
        disabled={disabled}
        onClick={() => editor.chain().focus().setTextAlign('justify').run()}
      >
        <AlignJustify className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>

      <ToolbarDivider />

      {/* Lists, Blockquote, Indentation */}
      <ToolbarButton
        label="Bullet list"
        active={editor.isActive('bulletList')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleBulletList().run()}
      >
        <List className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Numbered list"
        active={editor.isActive('orderedList')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleOrderedList().run()}
      >
        <ListOrdered className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Blockquote"
        active={editor.isActive('blockquote')}
        disabled={disabled}
        onClick={() => editor.chain().focus().toggleBlockquote().run()}
      >
        <Quote className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Decrease indent"
        shortcut="Shift+Tab"
        disabled={disabled}
        onClick={() => {
          if (editor.isActive('listItem')) {
            editor.chain().focus().liftListItem('listItem').run();
          } else {
            editor.chain().focus().outdent().run();
          }
        }}
      >
        <Outdent className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
      <ToolbarButton
        label="Increase indent"
        shortcut="Tab"
        disabled={disabled}
        onClick={() => {
          if (editor.isActive('listItem')) {
            editor.chain().focus().sinkListItem('listItem').run();
          } else {
            editor.chain().focus().indent().run();
          }
        }}
      >
        <Indent className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>

      <ToolbarDivider />

      {/* Hyperlink, Divider, Clear formatting */}
      <div className="relative">
        <ToolbarButton
          label={isLinkActive ? 'Edit link' : 'Insert link'}
          active={isLinkActive || openPopover === 'link'}
          disabled={disabled}
          onClick={handleOpenLinkPopover}
        >
          <Link2 className="h-3.5 w-3.5" strokeWidth={1.75} />
        </ToolbarButton>
        {openPopover === 'link' && (
          <div className="absolute right-0 top-9 z-30 w-72 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-elevated)] p-3 shadow-[var(--shadow-md)]">
            <form onSubmit={handleApplyLink} className="space-y-2">
              <label
                htmlFor="editor-link-url"
                className="block text-xs font-medium text-[var(--color-text-primary)]"
              >
                Hyperlink URL
              </label>
              <input
                id="editor-link-url"
                type="text"
                value={linkUrl}
                onChange={(e) => {
                  setLinkUrl(e.target.value);
                  if (linkError) setLinkError('');
                }}
                placeholder="https://example.com or mailto:team@company.com"
                autoFocus
                className="w-full rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-1.5 text-xs text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-primary)] focus:outline-none"
              />
              {linkError && (
                <p role="alert" className="text-[11px] text-[var(--color-error-text)]">
                  {linkError}
                </p>
              )}
              <div className="flex items-center justify-between gap-2 pt-1">
                {isLinkActive ? (
                  <Button
                    type="button"
                    size="xs"
                    variant="ghost"
                    onClick={handleRemoveLink}
                    leftIcon={<Unlink className="h-3 w-3" />}
                  >
                    Remove
                  </Button>
                ) : (
                  <span />
                )}
                <div className="flex items-center gap-1.5">
                  <Button
                    type="button"
                    size="xs"
                    variant="outline"
                    onClick={() => {
                      setOpenPopover(null);
                      setLinkError('');
                    }}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" size="xs">
                    Apply
                  </Button>
                </div>
              </div>
            </form>
          </div>
        )}
      </div>

      {isLinkActive && (
        <ToolbarButton label="Remove link" disabled={disabled} onClick={handleRemoveLink}>
          <Unlink className="h-3.5 w-3.5" strokeWidth={1.75} />
        </ToolbarButton>
      )}

      <ToolbarButton
        label="Insert horizontal divider"
        disabled={disabled}
        onClick={() => editor.chain().focus().setHorizontalRule().run()}
      >
        <Minus className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>

      <ToolbarButton
        label="Clear formatting"
        disabled={disabled}
        onClick={() => editor.chain().focus().unsetAllMarks().clearNodes().run()}
      >
        <Eraser className="h-3.5 w-3.5" strokeWidth={1.75} />
      </ToolbarButton>
    </div>
  );
}
