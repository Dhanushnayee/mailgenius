import { Button, Input } from '../ui';

export default function EmailSearchBar({
  value = '',
  onChange,
  onSubmit,
  loading = false,
}) {
  const handleFormSubmit = (e) => {
    e.preventDefault();
    onSubmit?.(value);
  };

  return (
    <form onSubmit={handleFormSubmit} className="flex flex-wrap items-center gap-2">
      <div className="min-w-[240px] flex-1">
        <Input
          type="search"
          value={value}
          onChange={(e) => onChange?.(e.target.value)}
          onClear={() => onChange?.('')}
          placeholder='Search drafts & templates (e.g., "Q4 roadmap" client@example.com)...'
          aria-label="Search emails and templates"
        />
      </div>

      <Button type="submit" variant="primary" disabled={loading}>
        {loading ? 'Searching...' : 'Search'}
      </Button>
    </form>
  );
}
