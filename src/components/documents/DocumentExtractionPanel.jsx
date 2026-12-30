import { useState } from 'react';
import { Database } from 'lucide-react';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from '@/components/ui';

export default function DocumentExtractionPanel({
  document,
  interactions = [],
  onExtract,
  busy = false,
}) {
  const [customFieldsInput, setCustomFieldsInput] = useState('');
  const isReady = document?.processing_status === 'completed';

  const latest = interactions.find((item) => item.operation_type === 'extract') || null;
  const payload = latest?.result_payload || null;

  const handleRun = () => {
    const fields = customFieldsInput
      .split(',')
      .map((f) => f.trim())
      .filter(Boolean)
      .slice(0, 20);
    onExtract({ customFields: fields, forceRefresh: false });
  };

  const listGroups = [
    ['names', 'Names'],
    ['organizations', 'Organizations'],
    ['dates', 'Dates'],
    ['amounts', 'Amounts'],
    ['addresses', 'Addresses'],
    ['contacts', 'Contacts'],
    ['reference_numbers', 'Reference Numbers'],
    ['deadlines', 'Deadlines'],
    ['decisions', 'Decisions'],
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Structured Data Extraction</CardTitle>
        <CardDescription>
          Extract factual names, organizations, dates, amounts, contacts, action items, deadlines,
          clauses, and optional custom fields.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[240px] flex-1">
            <label htmlFor="custom-fields-input" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
              Custom Fields (Optional, comma-separated)
            </label>
            <Input
              id="custom-fields-input"
              value={customFieldsInput}
              onChange={(e) => setCustomFieldsInput(e.target.value)}
              placeholder="e.g., invoice_number, renewal_term, governing_law"
            />
          </div>
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={busy}
            disabled={!isReady}
            leftIcon={<Database className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={handleRun}
          >
            Extract Structured Data
          </Button>
        </div>

        {payload && (
          <div className="space-y-4 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs">
            <div className="grid gap-3 sm:grid-cols-2">
              {listGroups.map(([key, label]) => {
                const items = payload[key] || [];
                if (!items.length) return null;
                return (
                  <div key={key}>
                    <p className="font-semibold text-[var(--color-text)]">{label}</p>
                    <p className="mt-0.5 text-[var(--color-text-secondary)]">{items.join(', ')}</p>
                  </div>
                );
              })}
            </div>

            {(payload.action_items || []).length > 0 && (
              <div>
                <p className="font-semibold text-[var(--color-text)]">Action Items</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[var(--color-text-secondary)]">
                  {payload.action_items.map((ai, idx) => (
                    <li key={idx}>
                      {ai.description}
                      {ai.owner ? ` (Owner: ${ai.owner})` : ''}
                      {ai.deadline ? ` [Due: ${ai.deadline}]` : ''}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {payload.custom_fields && Object.keys(payload.custom_fields).length > 0 && (
              <div>
                <p className="font-semibold text-[var(--color-text)]">Custom Fields</p>
                <div className="mt-1 space-y-1">
                  {Object.entries(payload.custom_fields).map(([k, v]) => (
                    <p key={k} className="text-[var(--color-text-secondary)]">
                      <span className="font-medium text-[var(--color-text)]">{k}: </span>
                      {Array.isArray(v) ? v.join(', ') : v ?? 'Not found in document'}
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
