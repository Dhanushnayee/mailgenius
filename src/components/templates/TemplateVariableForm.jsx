import { AlertCircle } from 'lucide-react';
import { Input } from '../ui';

export default function TemplateVariableForm({
  variables = [],
  values = {},
  missingRequired = [],
  onChange,
}) {
  if (!variables.length) {
    return (
      <p className="rounded-lg border border-dashed border-[var(--color-border-default)] p-3 text-xs text-[var(--color-text-muted)]">
        This template has no dynamic placeholders. You can use it immediately as-is.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {missingRequired.length > 0 && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            Fill in the required fields before applying:{' '}
            <strong>{missingRequired.join(', ')}</strong>
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {variables.map((v) => {
          const isMissing = missingRequired.includes(v.variable_name);
          const fieldId = `tpl-var-${v.variable_name}`;
          return (
            <div key={v.variable_name} className="space-y-1">
              <label
                htmlFor={fieldId}
                className="flex items-center justify-between text-xs font-medium text-[var(--color-text-primary)]"
              >
                <span>
                  {v.display_label || v.variable_name}
                  {v.required && <span className="ml-0.5 text-red-500">*</span>}
                </span>
                <code className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--color-text-muted)]">
                  {`{{${v.variable_name}}}`}
                </code>
              </label>
              <Input
                id={fieldId}
                value={values[v.variable_name] ?? v.default_value ?? ''}
                onChange={(e) => onChange(v.variable_name, e.target.value)}
                placeholder={
                  v.default_value
                    ? `Default: ${v.default_value}`
                    : `Enter ${v.display_label || v.variable_name}`
                }
                error={isMissing ? 'Required variable' : undefined}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
