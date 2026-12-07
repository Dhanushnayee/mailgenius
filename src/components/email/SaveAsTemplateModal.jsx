import { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { TEMPLATE_CATEGORY_GROUPS } from '../../constants/phase13Management';
import { createTemplate } from '../../services/emailTemplateService';
import { Button, Input, Modal, Textarea } from '../ui';

/**
 * Quick Save Current Email as Reusable Template modal inside ComposeEmail.
 */
export default function SaveAsTemplateModal({
  open,
  onClose,
  subject = '',
  bodyHtml = '',
  onSaved,
}) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('business_inquiry');
  const [tagsRaw, setTagsRaw] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setName(subject ? `${subject.slice(0, 80)} Template` : '');
    setDescription('');
    setCategory('business_inquiry');
    setTagsRaw('');
    setError(null);
  }, [open, subject]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError('Enter a name for your template.');
      return;
    }
    setSaving(true);
    try {
      const tags = tagsRaw
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const created = await createTemplate({
        name: name.trim(),
        description: description.trim(),
        category,
        subject: subject || '',
        body_html: bodyHtml || '',
        tags,
      });
      onSaved?.(created);
      onClose?.();
    } catch (err) {
      setError(err?.message || 'Unable to save email as template.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Save Current Email as Template"
      description="Store the current subject and message body as a reusable template in your library."
      size="md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
          >
            {error}
          </div>
        )}

        <div className="space-y-1.5">
          <label
            htmlFor="save-tpl-name"
            className="text-sm font-medium text-[var(--color-text-primary)]"
          >
            Template Name <span className="text-red-500">*</span>
          </label>
          <Input
            id="save-tpl-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g., Weekly Client Check-In"
            maxLength={140}
            required
          />
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="save-tpl-category"
            className="text-sm font-medium text-[var(--color-text-primary)]"
          >
            Category
          </label>
          <select
            id="save-tpl-category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="h-10 w-full rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-3 text-sm text-[var(--color-text-primary)]"
          >
            {TEMPLATE_CATEGORY_GROUPS.map((group) => (
              <optgroup key={group.id} label={group.label}>
                {group.categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="save-tpl-desc"
            className="text-sm font-medium text-[var(--color-text-primary)]"
          >
            Description
          </label>
          <Textarea
            id="save-tpl-desc"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Optional notes on when to use this template..."
            rows={2}
            maxLength={500}
          />
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="save-tpl-tags"
            className="text-sm font-medium text-[var(--color-text-primary)]"
          >
            Tags (comma-separated)
          </label>
          <Input
            id="save-tpl-tags"
            value={tagsRaw}
            onChange={(e) => setTagsRaw(e.target.value)}
            placeholder="client, follow-up, weekly"
          />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="ghost" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={saving} className="gap-1.5">
            <Save className="h-4 w-4" />
            {saving ? 'Saving...' : 'Save Template'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
