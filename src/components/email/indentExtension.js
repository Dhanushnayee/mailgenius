import { Extension } from '@tiptap/react';

const MAX_INDENT_LEVEL = 6;
const INDENT_STEP_PX = 24;

/**
 * Custom TipTap v3 block indentation extension for paragraphs, headings, and blockquotes.
 * Emits inline margin-left + data-indent attributes matching the backend HTML sanitizer allowlist.
 */
export const IndentExtension = Extension.create({
  name: 'indent',

  addOptions() {
    return {
      types: ['paragraph', 'heading', 'blockquote'],
      minLevel: 0,
      maxLevel: MAX_INDENT_LEVEL,
    };
  },

  addGlobalAttributes() {
    return [
      {
        types: this.options.types,
        attributes: {
          indent: {
            default: 0,
            parseHTML: (element) => {
              const dataIndent = Number.parseInt(element.getAttribute('data-indent') || '0', 10);
              if (Number.isFinite(dataIndent) && dataIndent > 0) {
                return Math.min(dataIndent, this.options.maxLevel);
              }
              const marginLeft = element.style?.marginLeft || '';
              const pxMatch = marginLeft.match(/^(\d+)px$/);
              if (pxMatch) {
                const computed = Math.round(Number.parseInt(pxMatch[1], 10) / INDENT_STEP_PX);
                return Math.min(Math.max(computed, 0), this.options.maxLevel);
              }
              return 0;
            },
            renderHTML: (attributes) => {
              const level = Number(attributes.indent) || 0;
              if (level <= 0) {
                return {};
              }
              return {
                'data-indent': String(level),
                style: `margin-left: ${level * INDENT_STEP_PX}px`,
              };
            },
          },
        },
      },
    ];
  },

  addCommands() {
    const updateIndent =
      (delta) =>
      ({ tr, state, dispatch }) => {
        const { selection } = state;
        let changed = false;

        state.doc.nodesBetween(selection.from, selection.to, (node, pos) => {
          if (!this.options.types.includes(node.type.name)) {
            return;
          }
          const currentLevel = Number(node.attrs.indent) || 0;
          const nextLevel = Math.min(
            this.options.maxLevel,
            Math.max(this.options.minLevel, currentLevel + delta),
          );
          if (nextLevel !== currentLevel) {
            tr.setNodeMarkup(pos, undefined, { ...node.attrs, indent: nextLevel });
            changed = true;
          }
        });

        if (changed && dispatch) {
          dispatch(tr);
        }
        return changed;
      };

    return {
      indent: () => updateIndent(1),
      outdent: () => updateIndent(-1),
    };
  },

  addKeyboardShortcuts() {
    return {
      Tab: () => {
        if (this.editor.isActive('listItem')) {
          return this.editor.commands.sinkListItem('listItem');
        }
        return this.editor.commands.indent();
      },
      'Shift-Tab': () => {
        if (this.editor.isActive('listItem')) {
          return this.editor.commands.liftListItem('listItem');
        }
        return this.editor.commands.outdent();
      },
    };
  },
});

export default IndentExtension;
