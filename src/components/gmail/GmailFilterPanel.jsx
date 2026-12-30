import { RotateCcw } from 'lucide-react';
import { Button, Input, Select } from '@/components/ui';
import { GMAIL_SORT_OPTIONS } from '@/constants/gmailInbox';

/**
 * Filter panel for synchronized Gmail messages: unread, starred, important, attachments,
 * sender, date range, and sort order.
 */
export default function GmailFilterPanel({
  filters,
  onChange,
  onReset,
  hasActiveFilters = false,
}) {
  return (
    <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 space-y-3">
      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
        <Input
          label="Sender"
          placeholder="name or email"
          value={filters.sender || ''}
          onChange={(e) => onChange?.({ sender: e.target.value })}
        />

        <Select
          label="Read Status"
          value={filters.unread || ''}
          onChange={(e) => onChange?.({ unread: e.target.value })}
          options={[
            { value: '', label: 'All messages' },
            { value: 'true', label: 'Unread only' },
            { value: 'false', label: 'Read only' },
          ]}
        />

        <Select
          label="Sort By"
          value={filters.sort || 'newest'}
          onChange={(e) => onChange?.({ sort: e.target.value })}
          options={GMAIL_SORT_OPTIONS}
        />

        <Select
          label="Attachments"
          value={filters.has_attachments || ''}
          onChange={(e) => onChange?.({ has_attachments: e.target.value })}
          options={[
            { value: '', label: 'Any' },
            { value: 'true', label: 'Has attachments' },
          ]}
        />

        <Input
          label="From Date"
          type="date"
          value={filters.date_from || ''}
          onChange={(e) => onChange?.({ date_from: e.target.value })}
        />

        <Input
          label="To Date"
          type="date"
          value={filters.date_to || ''}
          onChange={(e) => onChange?.({ date_to: e.target.value })}
        />

        <Select
          label="Starred"
          value={filters.starred || ''}
          onChange={(e) => onChange?.({ starred: e.target.value })}
          options={[
            { value: '', label: 'All' },
            { value: 'true', label: 'Starred only' },
          ]}
        />

        <Select
          label="Importance"
          value={filters.important || ''}
          onChange={(e) => onChange?.({ important: e.target.value })}
          options={[
            { value: '', label: 'All' },
            { value: 'true', label: 'Important only' },
          ]}
        />
      </div>

      {hasActiveFilters && (
        <div className="flex justify-end">
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => onReset?.()}
            leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
          >
            Clear Filters
          </Button>
        </div>
      )}
    </div>
  );
}
