import { useMemo, useState } from 'react';
import { Plus, Save, Sparkles, Tag, Trash2, Variable } from 'lucide-react';
import {
  detectTemplateVariables,
  formatVariableLabel,
  STANDARD_TEMPLATE_VARIABLES,
  TEMPLATE_CATEGORY_GROUPS,
} from '../../constants/phase13Management';
import RichTextEditor from '../email/RichTextEditor';
import { Badge, Button, Card, CardContent, Input, Textarea } from '../ui';

export default function TemplateForm({
  initialValues = null,
  submitting = false,
  submitLabel = 'Save Template',
  onSubmit,
  onCancel,
}) {
  const [name, setName] = useState(initialValues?.name || '');
  const [description, setDescription] = useState(initialValues?.description || '');
  const [category, setCategory] = useState(initialValues?.category || 'business_inquiry');
  const [subject, setSubject] = useState(initialValues?.subject || '');
  const [bodyHtml, setBodyHtml] = useState(initialValues?.body_html || '');
  const [tags, setTags] = useState(initialValues?.tags || []);
  const [tagInput, setTagInput] = useState('');
  const [isFavorite, setIsFavorite] = useState(Boolean(initialValues?.is_favorite));
  const [customVars, setCustomVars] = useState(() => {
    const map = {};
    for (const v of initialValues?.variables || []) {
      map[v.variable_name] = {
        variable_name: v.variable_name,
        display_label: v.display_label || formatVariableLabel(v.variable_name),
        required: Boolean(v.required),
        default_value: v.default_value || '',
      };
    }
    return map;
  });
  const [newVarName, setNewVarName] = useState('');
  const [formError, setFormError] = useState(null);

  const detectedNames = useMemo(
    () => detectTemplateVariables(subject, bodyHtml),
    [subject, bodyHtml]
  );

  const mergedVariables = useMemo(() => {
    const ordered = [...detectedNames];
    for (const key of Object.keys(customVars)) {
      if (!ordered.includes(key)) ordered.push(key);
    }
    return ordered.map((varName) => {
      if (customVars[varName]) return customVars[varName];
      const std = STANDARD_TEMPLATE_VARIABLES.find((s) => s.variable_name === varName);
      return {
        variable_name: varName,
        display_label: std?.display_label || formatVariableLabel(varName),
        required: Boolean(std?.required),
        default_value: '',
      };
    });
  }, [detectedNames, customVars]);

  const handleAddTag = () => {
    const cleaned = tagInput.trim().replace(/^#/, '');
    if (!cleaned) return;
    if (!tags.some((t) => t.toLowerCase() === cleaned.toLowerCase()) && tags.length < 15) {
      setTags((prev) => [...prev, cleaned]);
    }
    setTagInput('');
  };

  const handleRemoveTag = (target) => {
    setTags((prev) => prev.filter((t) => t !== target));
  };

  const handleInsertVariableToken = (varName) => {
    const token = `{{${varName}}}`;
    setBodyHtml((prev) => `${prev || ''}<p>${token}</p>`);
  };

  const handleAddCustomVariable = () => {
    const cleaned = newVarName.trim().toLowerCase().replace(/[^a-z0-9_]+/g, '_');
    if (!cleaned || !/^[a-z][a-z0-9_]{0,63}$/.test(cleaned)) {
      setFormError('Variable names must start with a letter and use letters, numbers, or underscores.');
      return;
    }
    setFormError(null);
    setCustomVars((prev) => ({
      ...prev,
      [cleaned]: {
        variable_name: cleaned,
        display_label: formatVariableLabel(cleaned),
        required: false,
        default_value: '',
      },
    }));
    setNewVarName('');
  };

  const updateVarMeta = (varName, patch) => {
    setCustomVars((prev) => {
      const current = prev[varName] || {
        variable_name: varName,
        display_label: formatVariableLabel(varName),
        required: false,
        default_value: '',
      };
      return { ...prev, [varName]: { ...current, ...patch } };
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError(null);
    if (!name.trim()) {
      setFormError('Template name is required.');
      return;
    }
    try {
      await onSubmit?.({
        name: name.trim(),
        description: description.trim(),
        category,
        subject: subject.trim(),
        body_html: bodyHtml,
        tags,
        is_favorite: isFavorite,
        variables: mergedVariables,
      });
    } catch (err) {
      setFormError(err?.message || 'Unable to save template.');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {formError && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
        >
          {formError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card>
            <CardContent className="space-y-4 p-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label
                    htmlFor="template-name"
                    className="text-sm font-medium text-[var(--color-text-primary)]"
                  >
                    Template Name <span className="text-red-500">*</span>
                  </label>
                  <Input
                    id="template-name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g., Executive Project Status Update"
                    maxLength={140}
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="template-category"
                    className="text-sm font-medium text-[var(--color-text-primary)]"
                  >
                    Category <span className="text-red-500">*</span>
                  </label>
                  <select
                    id="template-category"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="h-10 w-full rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-3 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-brand-primary)] focus:outline-none"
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
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="template-description"
                  className="text-sm font-medium text-[var(--color-text-primary)]"
                >
                  Description
                </label>
                <Textarea
                  id="template-description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Briefly explain when to use this template..."
                  rows={2}
                  maxLength={500}
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="template-subject"
                  className="text-sm font-medium text-[var(--color-text-primary)]"
                >
                  Default Subject (supports {'{{variables}}'})
                </label>
                <Input
                  id="template-subject"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g., {{project_name}} Weekly Update — {{date}}"
                  maxLength={255}
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label className="text-sm font-medium text-[var(--color-text-primary)]">
                    Template Body
                  </label>
                  <span className="text-xs text-[var(--color-text-muted)]">
                    Use {'{{variable_name}}'} placeholders for dynamic fields
                  </span>
                </div>
                <RichTextEditor
                  value={bodyHtml}
                  onChange={setBodyHtml}
                  placeholder="Hello {{recipient_name}}, ..."
                  draftKey={initialValues?.id || 'new-template'}
                />
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardContent className="space-y-4 p-5">
              <div className="flex items-center gap-2">
                <Variable className="h-4 w-4 text-[var(--color-brand-primary)]" />
                <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
                  Dynamic Variables ({mergedVariables.length})
                </h3>
              </div>

              <div>
                <p className="mb-2 text-xs text-[var(--color-text-muted)]">
                  Quick-insert common variables into body:
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {STANDARD_TEMPLATE_VARIABLES.slice(0, 8).map((sv) => (
                    <button
                      key={sv.variable_name}
                      type="button"
                      onClick={() => handleInsertVariableToken(sv.variable_name)}
                      className="rounded border border-[var(--color-border-default)] bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] text-[var(--color-text-secondary)] hover:border-[var(--color-brand-primary)] hover:text-[var(--color-brand-primary)]"
                    >
                      + {`{{${sv.variable_name}}}`}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex gap-2">
                <Input
                  value={newVarName}
                  onChange={(e) => setNewVarName(e.target.value)}
                  placeholder="custom_field"
                  aria-label="Custom variable name"
                  className="text-xs"
                />
                <Button type="button" variant="outline" size="sm" onClick={handleAddCustomVariable}>
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </div>

              {mergedVariables.length > 0 ? (
                <div className="max-h-64 space-y-2.5 overflow-y-auto pr-1">
                  {mergedVariables.map((v) => (
                    <div
                      key={v.variable_name}
                      className="space-y-1.5 rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)]/40 p-2.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <code className="text-xs font-medium text-[var(--color-brand-primary)]">
                          {`{{${v.variable_name}}}`}
                        </code>
                        <label className="flex items-center gap-1.5 text-[11px] text-[var(--color-text-secondary)]">
                          <input
                            type="checkbox"
                            checked={Boolean(v.required)}
                            onChange={(e) =>
                              updateVarMeta(v.variable_name, { required: e.target.checked })
                            }
                          />
                          Required
                        </label>
                      </div>
                      <Input
                        value={v.default_value || ''}
                        onChange={(e) =>
                          updateVarMeta(v.variable_name, { default_value: e.target.value })
                        }
                        placeholder="Optional default value"
                        className="h-8 text-xs"
                      />
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[var(--color-text-muted)]">
                  No placeholders detected yet. Type {'{{recipient_name}}'} in subject or body.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-3 p-5">
              <div className="flex items-center gap-2">
                <Tag className="h-4 w-4 text-[var(--color-brand-primary)]" />
                <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
                  Tags & Organization
                </h3>
              </div>

              <div className="flex gap-2">
                <Input
                  value={tagInput}
                  onChange={(e) => setTagInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      handleAddTag();
                    }
                  }}
                  placeholder="Add tag (e.g., onboarding)"
                  aria-label="Add template tag"
                />
                <Button type="button" variant="outline" size="sm" onClick={handleAddTag}>
                  Add
                </Button>
              </div>

              {tags.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {tags.map((tag) => (
                    <Badge key={tag} variant="secondary" className="gap-1">
                      #{tag}
                      <button
                        type="button"
                        onClick={() => handleRemoveTag(tag)}
                        aria-label={`Remove tag ${tag}`}
                        className="ml-0.5 hover:text-red-500"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </Badge>
                  ))}
                </div>
              )}

              <label className="flex items-center gap-2 pt-1 text-sm text-[var(--color-text-primary)]">
                <input
                  type="checkbox"
                  checked={isFavorite}
                  onChange={(e) => setIsFavorite(e.target.checked)}
                />
                <Sparkles className="h-3.5 w-3.5 text-amber-500" />
                Mark as Favorite Template
              </label>
            </CardContent>
          </Card>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2.5 border-t border-[var(--color-border-subtle)] pt-4">
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel} disabled={submitting}>
            Cancel
          </Button>
        )}
        <Button type="submit" variant="primary" disabled={submitting} className="gap-1.5">
          <Save className="h-4 w-4" />
          {submitting ? 'Saving...' : submitLabel}
        </Button>
      </div>
    </form>
  );
}
